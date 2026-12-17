from datetime import datetime, timedelta

from core.routing_engine import delivered, international, now_local


def shift(t):
    if t.hour >= 23 or t.hour < 5:
        return "Noche · tráfico interzonal"
    if t.hour < 9:
        return "Madrugada · distribución provincial"
    if 16 <= t.hour < 22:
        return "Tarde · clasificación de salida"
    return "Fuera de las franjas orientativas"


def estimate(item, cat, now=None, campaign=False, holidays=(), cp=None, mode="auto"):
    now = now or now_local()
    raw = item["raw"]
    official = raw.get("date_delivery_sum")
    if official not in (None, "", [], {}):
        return "Correos · fecha oficial", str(official), ["Valor de date_delivery_sum"]
    if delivered(item):
        return "Seguimiento", "Entregado", []
    product = item["fields"]["Producto"]
    cp = cp or item["fields"].get("CP", "")
    rural = cat.centers.get(cat.destination(cp), {}).get("rural")
    hours = cat.data["products"].get(product, {}).get("hours")
    events = [e for e in item["events"] if e["at"]]
    bases = [
        e for e in events if str(e.get("summaryText")).strip().lower().startswith(("clasific", "admit"))
    ]
    if not hours or not bases:
        return "Sin estimación", "Sin plazo o sin admisión / clasificación", []
    if international(item, mode) or any(
        p in {"07", "35", "38", "51", "52"} for p in [cp[:2]] + [e["codired"][:2] for e in events]
    ):
        return (
            "Sin estimación",
            "Trayecto fuera del modelo peninsular",
            ["Consulta la fecha oficial de entrega."],
        )
    base = bases[-1]["at"]
    lo, hi = hours
    start, end = [base + timedelta(hours=h) for h in hours]
    notes = [f"Base {base:%d/%m %H:%M:%S} · {shift(base)}. Turno actual · {shift(now)}."]
    if 22 <= base.hour < 23:
        notes.append("Cerca del cambio de turno. Podría perder la salida nocturna.")
        end += timedelta(days=1)
    if product == "PK" and rural:
        p = cp[:2]
        notes.append(
            f"Destino rural · opción 24 h si llega a {p} antes de la salida de 07:00–09:00. "
            "Opción 48 h si sigue en Madrid o Valladolid a las 08:30–09:00."
        )
        early = datetime.combine(base.date() + timedelta(days=int(base.hour >= 9)), datetime.min.time())
        cutoff = early.replace(hour=8, minute=30)
        scans = [e for e in events if e["codired"] and early <= e["at"] <= now]
        if scans and scans[-1]["codired"][:2] == p and scans[-1]["at"] < early.replace(hour=9):
            notes.append("Lectura provincial temprana compatible con la primera salida.")
        elif scans and scans[-1]["at"] >= cutoff and scans[-1]["codired"][:2] in ("28", "47"):
            start = end
            notes.append(
                "Última lectura fuera de la provincia tras el corte. Más probable el segundo día."
            )
    if campaign:
        end += timedelta(days=1)
        notes.append("Campaña alta · margen local adicional de 24 h.")
    days = [start.date() + timedelta(days=i) for i in range((end.date() - start.date()).days + 1)]
    if any(d.weekday() > 4 or d.isoformat() in holidays for d in days):
        notes.append("Coincide con fin de semana o festivo configurado. Posible demora.")
    if now > end:
        notes.append("Ventana superada. Actualiza el seguimiento.")
    fmt = "%d/%m/%Y %H:%M"
    window = start.strftime(fmt) + (" – " + end.strftime(fmt) if end != start else "")
    return f"Estimación local · {lo}–{hi} h", window, notes
