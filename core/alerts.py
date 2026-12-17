"""Notificaciones ntfy con cola transaccional y configuración protegida por Windows."""

import ctypes
import hashlib
import ipaddress
import json
import re
from dataclasses import asdict, dataclass
from urllib.parse import urlsplit

import requests

from core.parser import parse


class Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("ptr", ctypes.c_void_p)]


def protect(data, decrypt=False):
    """DPAPI con el perfil del usuario. La configuración completa se protege como una unidad."""
    buf = ctypes.create_string_buffer(data)
    src = Blob(len(data), ctypes.cast(buf, ctypes.c_void_p))
    dst = Blob()
    fn = ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
    if not fn(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(dst)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(dst.ptr, dst.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(dst.ptr))


@dataclass(frozen=True)
class Settings:
    server: str = "https://ntfy.sh"
    topic: str = ""
    token: str = ""
    enabled: bool = False
    auto: bool = False
    minutes: int = 30
    full: bool = False
    dark: bool = False

    def validate(self, testing=False):
        if not (testing or self.enabled):
            return
        u = urlsplit(self.server)
        host = u.hostname
        if (
            not host
            or u.query
            or u.fragment
            or u.username
            or u.password
            or "\\" in self.server
            or any(c.isspace() for c in self.server)
        ):
            raise ValueError("Indica la URL del servidor sin tema, credenciales ni parámetros.")
        _ = u.port
        try:
            local = ipaddress.ip_address(host).is_loopback
        except ValueError:
            local = host == "localhost"
        if u.scheme != "https" and not (u.scheme == "http" and local):
            raise ValueError("Utiliza HTTPS. HTTP solo está disponible en este equipo.")
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", self.topic):
            raise ValueError("Escribe el tema de ntfy con letras, números, guiones o guiones bajos.")
        if self.token and not re.fullmatch(r"[\x21-\x7e]+", self.token):
            raise ValueError("El token contiene caracteres no válidos.")

    @property
    def endpoint(self):
        return self.server.rstrip("/") + "/" + self.topic

    @property
    def key(self):
        return hashlib.sha256(self.endpoint.encode()).hexdigest()


def publish(settings, title, text):
    settings.validate(testing=True)
    headers = {"Title": title, "Tags": "package", "Content-Type": "text/plain; charset=utf-8"}
    if settings.token:
        headers["Authorization"] = "Bearer " + settings.token
    try:
        resp = requests.post(
            settings.endpoint,
            data=text.encode("utf8"),
            headers=headers,
            timeout=(4, 9),
            allow_redirects=False,
        )
        if not 200 <= resp.status_code < 300:
            raise ValueError(
                f"ntfy respondió HTTP {resp.status_code}. Revisa la URL, el tema y los permisos."
            )
        result = resp.json()
        if (
            not isinstance(result, dict)
            or not result.get("id")
            or result.get("topic") != settings.topic
        ):
            raise ValueError("El servidor no confirmó el aviso en el tema seleccionado.")
    except requests.RequestException:
        raise ValueError(
            "No se pudo confirmar el aviso. Comprueba la red y el servidor ntfy."
        ) from None


def signature(p):
    raw = p["raw"]
    events = sorted(json.dumps(e, sort_keys=True, ensure_ascii=False) for e in raw.get("events") or [])
    return events, raw.get("date_delivery_sum"), raw.get("modify"), raw.get("customs")


def notice(old, p, full=False):
    if old and signature(old) == signature(p):
        return None
    raw = p["raw"]
    err = raw.get("error")
    if isinstance(err, dict) and str(err.get("errorCode", "0")) != "0":
        return None
    last = p["events"][-1] if p["events"] else {}
    code = p["code"]
    ref = code if full else ("•••• " + code[-4:] if len(code) > 4 else "••••")

    def clean(s):
        return " ".join(str(s).split())[:100]

    status = " · ".join(
        dict.fromkeys(clean(last[k]) for k in ("desPhase", "summaryText") if last.get(k))
    )
    parts = [clean(ref), status or "Sin eventos"]
    if last.get("at"):
        parts.append(last["at"].strftime("%d/%m %H:%M"))
    if old:
        for field, label in [
            ("date_delivery_sum", "Fecha de entrega"),
            ("modify", "Modify"),
            ("customs", "Aduanas"),
        ]:
            if raw.get(field) != old["raw"].get(field):
                parts.append(label + " · cambio")
    return ("Seguimiento actualizado" if old else "Nuevo paquete en Correos", "  |  ".join(parts))


class Alerts:
    def __init__(self, db):
        self.db = db
        db.executescript("""
        CREATE TABLE IF NOT EXISTS preferences(id INTEGER PRIMARY KEY, encrypted BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY, snapshot INTEGER, dest TEXT,
            code TEXT, title TEXT, message TEXT, status TEXT DEFAULT 'pending', UNIQUE(snapshot,code));
        """)
        self.prefs = Settings()
        self.error = ""
        row = db.execute("SELECT encrypted FROM preferences WHERE id=1").fetchone()
        if row:
            try:
                self.prefs = Settings(**json.loads(protect(row[0], True)))
                self.prefs.validate()
            except (OSError, ValueError, TypeError):
                self.error = "No se pudieron leer los ajustes de Windows. Vuelve a guardarlos para activar los avisos."

    def save(self, prefs):
        prefs.validate()
        data = protect(json.dumps(asdict(prefs)).encode())
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO preferences VALUES(1,?)", (data,))
            if self.prefs.key != prefs.key or not prefs.enabled or (self.prefs.full and not prefs.full):
                self.db.execute("DELETE FROM alerts WHERE status!='sent'")
        self.prefs = prefs

    def enqueue(self, uid, items):
        if not self.prefs.enabled:
            return
        for p in items:
            row = self.db.execute(
                """SELECT payload,idx FROM packages JOIN snapshots ON snapshot=id
                WHERE code=? AND snapshot<? ORDER BY snapshot DESC LIMIT 1""",
                (p["code"], uid),
            ).fetchone()
            prior = parse(json.loads(row[0]))[row[1]] if row else None
            event = notice(prior, p, self.prefs.full)
            if event:
                self.db.execute(
                    "INSERT OR IGNORE INTO alerts(snapshot,dest,code,title,message) VALUES (?,?,?,?,?)",
                    (uid, self.prefs.key, p["code"], *event),
                )

    def pending(self):
        if self.prefs.enabled:
            return self.db.execute(
                "SELECT id,title,message FROM alerts WHERE status='pending' AND dest=? ORDER BY id LIMIT 1",
                (self.prefs.key,),
            ).fetchone()

    def complete(self, i, ok):
        with self.db:
            self.db.execute("UPDATE alerts SET status=? WHERE id=?", ("sent" if ok else "failed", i))

    def retry(self):
        with self.db:
            self.db.execute(
                "UPDATE alerts SET status='pending' WHERE status='failed' AND dest=?", (self.prefs.key,)
            )

    def counts(self):
        return dict(
            self.db.execute(
                "SELECT status,count(*) FROM alerts WHERE dest=? GROUP BY status", (self.prefs.key,)
            )
        )
