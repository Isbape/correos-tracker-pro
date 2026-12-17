"""Sesión pública en memoria. Nunca guarda cookies ni credenciales en el histórico."""

import re
from urllib.parse import urlsplit

import requests

from core.parser import parse

LOCATOR = "https://www.correos.es/es/es/herramientas/localizador/envios"


def public_url(url):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or not (u.hostname or "").endswith(".correos.es")
        or u.port not in (None, 443)
        or u.username
        or u.password
        or u.query
        or u.fragment
    ):
        raise ValueError("Configura una URL HTTPS pública de Correos sin parámetros.")
    return url


class Client:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Referer": LOCATOR,
                "Origin": "https://www.correos.es",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CorreosTrackerPro/1.0",
            }
        )

    def query(self, code, config):
        if not re.fullmatch("[a-zA-Z0-9-]{4,64}", code):
            raise ValueError("Revisa el código de seguimiento.")
        if code.upper() in {"PKDEMO000000001X", "PKDEMO0000000010149348X"}:
            raise ValueError(
                "El envío de demostración es ficticio. Introduce un código real para consultar Correos."
            )
        url = public_url(config["url"])
        headers = dict(config.get("headers", {}))

        def get():
            return self.session.get(
                url,
                params={"text": code, "language": "ES"},
                headers=headers,
                timeout=(5, 12),
                allow_redirects=False,
            )

        try:
            response = get()
            if response.status_code == 401 and config.get("refresh_url"):
                method = config.get("refresh_method", "POST")
                if method not in ("GET", "POST"):
                    raise ValueError("Método de renovación incorrecto.")
                refresh = self.session.request(
                    method, public_url(config["refresh_url"]), timeout=(5, 10), allow_redirects=False
                )
                if refresh.status_code == 200:
                    token_field = config.get("token_field", "access_token")
                    if token_field:
                        value = refresh.json()
                        for key in token_field.split("."):
                            value = value.get(key, {}) if isinstance(value, dict) else None
                        if isinstance(value, str) and value:
                            headers["Authorization"] = "Bearer " + value
                    response = get()
            if response.status_code != 200:
                raise ValueError(
                    f"Correos respondió HTTP {response.status_code}. Puede requerir sesión o autorización."
                )
            if response.content.lstrip().startswith(b"<"):
                raise ValueError("Correos devolvió una página web. Puede requerir validación manual.")
            data = response.json()
            if isinstance(data, dict) and "shipment" not in data:
                info = data.get("moreInformation")
                desc = info.get("description") if isinstance(info, dict) else None
                raise ValueError(
                    str(desc or data.get("message") or "El servidor no devolvió datos de seguimiento.")
                )
            parse(data)
            return data
        except requests.RequestException as exc:
            raise ValueError(
                "No se obtuvo una respuesta JSON válida. Comprueba la red o utiliza el localizador."
            ) from exc
