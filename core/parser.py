"""El documento de entrada se conserva sin alterar para el inspector."""

import json
import re
from collections import Counter
from datetime import datetime

SYNC = "Admisión sincronizada tras el paso por cinta"


def decode(code):
    code = str(code or "").strip().upper()
    result = {"Producto": code[:2]}
    match = re.fullmatch(r"([A-Z]{2})([A-Z0-9]{6})([0-9]{7})([0-9]{2})([0-9]{5})([A-Z0-9])", code)
    if match:
        result.update(
            zip(["Producto", "Contrato", "Secuencial", "Bulto", "CP", "Control"], match.groups())
        )
    return result


def timestamp(e):
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(f"{e.get('eventDate')} {e.get('eventTime')}", fmt)
        except ValueError:
            pass
    return None


def parse(doc):
    if not isinstance(doc, dict) or not isinstance(doc.get("shipment"), list):
        raise ValueError("Se necesita un objeto JSON con una lista «shipment».")
    items = []
    for i, raw in enumerate(doc["shipment"], 1):
        if not isinstance(raw, dict):
            raise ValueError(f"Bulto {i} incorrecto.")
        code = raw.get("shipmentCode") or raw.get("expeditionCode")
        if not isinstance(code, str) or not code.strip():
            raise ValueError(f"Bulto {i} sin código. {raw.get('error') or ''}")
        events = raw.get("events")
        if events is None:
            events = []
        if not isinstance(events, list) or not all(isinstance(e, dict) for e in events):
            raise ValueError(f"Lista «events» incorrecta en el bulto {i}.")
        valid = []
        notes = []
        for e in events:
            stamp = timestamp(e)
            if not stamp:
                notes.append(
                    "Evento sin hora válida. Se muestra primero y se excluye de la estimación."
                )
            valid.append({**e, "at": stamp, "codired": str(e.get("codired") or "").strip()})
        valid.sort(key=lambda e: e["at"] or datetime.min)
        classified = None
        for e in valid:
            if not e["at"]:
                continue
            title = str(e.get("summaryText")).strip().casefold()
            if title.startswith("clasific"):
                classified = e
            if (
                title.startswith("admit")
                and classified
                and 0 < (e["at"] - classified["at"]).total_seconds() <= 3600
                and classified["codired"]
                and classified["codired"][:2] == e["codired"][:2]
            ):
                e["sync"] = True
                notes.append(SYNC)
        items.append(
            dict(
                code=code.strip(),
                raw=raw,
                events=valid,
                fields=decode(raw.get("shipmentCode")),
                notes=list(dict.fromkeys(notes)),
                index=i - 1,
            )
        )
    return items


def diff(old, new):
    if old is None:
        return ["Primera consulta"]

    def counts(p):
        return Counter(
            json.dumps(e, sort_keys=True, ensure_ascii=False) for e in p["raw"].get("events") or []
        )

    def codes(p):
        return {e["codired"] for e in p["events"] if e["codired"]}

    def phase(p):
        return p["events"][-1].get("phase") if p["events"] else None

    changes = []
    n = (counts(new) - counts(old)).total()
    if n:
        changes.append(f"{n} eventos nuevos o corregidos")
    if added := codes(new) - codes(old):
        changes.append("CODIRED nuevo · " + ", ".join(sorted(added)))
    if phase(new) != phase(old):
        changes.append(f"Fase {phase(old)} → {phase(new)}")
    for key in ("date_delivery_sum", "modify", "customs"):
        if old["raw"].get(key) != new["raw"].get(key):
            changes.append(f"Cambio en {key}")
    if not changes and new["raw"] != old["raw"]:
        changes.append("Otros campos actualizados")
    return changes
