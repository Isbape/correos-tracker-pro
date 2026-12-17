"""Grafo de hipótesis. Una lectura confirma un punto, nunca un vehículo."""

import heapq
from collections import defaultdict
from datetime import datetime
from itertools import count
from zoneinfo import ZoneInfo


def now_local():
    return datetime.now(ZoneInfo("Europe/Madrid")).replace(tzinfo=None)


def flag(item, group, key):
    value = item["raw"].get(group)
    return value.get(key) if isinstance(value, dict) else None


def delivered(item):
    if not item["events"]:
        return False
    last = item["events"][-1]
    return any(
        str(last.get(k, "")).strip().casefold().rstrip(".")
        in ("entregado", "entregada", "entrega realizada")
        for k in ("summaryText", "desPhase")
    )


def path(routes, start, end, product):
    edges = defaultdict(list)
    for r in routes:
        edges[r["from"]].append(r)
    serial = count()
    q = [(0, next(serial), start, [])]
    seen = set()
    while q:
        total, _, u, steps = heapq.heappop(q)
        if u == end:
            return steps
        if u in seen:
            continue
        seen.add(u)
        for edge in edges[u]:
            v = edge["to"]
            cost = edge.get("cost", 1)
            if product and product not in edge["priority_support"]:
                cost *= 3
            if product == "PK" and edge["vehicle"] in ("trailer_nocturno", "avion_carga"):
                cost *= 0.89
            heapq.heappush(q, (total + cost, next(serial), v, steps + [edge]))
    return None


def international(item, mode="auto"):
    raw = item["raw"]

    def foreign(key):
        val = raw.get(key)
        return isinstance(val, str) and val.strip().upper() not in ("", "ES", "ESP", "ESPAÑA", "SPAIN")

    if mode in ("import", "export"):
        return mode
    if foreign("destinationCountry") or foreign("destinationCountryCode"):
        return "export"
    if (
        foreign("originCountry")
        or foreign("originCountryCode")
        or flag(item, "customs", "callCustoms") is True
    ):
        return "import"
    return None


def route(item, cat, now=None, cp=None, mode="auto"):
    now = now or now_local()
    cp = cp or item["fields"].get("CP", "")
    product = item["fields"].get("Producto")
    target = cat.destination(cp)
    direction = international(item, mode)
    nodes, legs, notes = [], [], []
    observed = []
    for e in item["events"]:
        if not e["codired"] or e.get("sync") or not e["at"]:
            continue
        loc = cat.resolve(e["codired"])
        k = loc["center"]
        if not k:
            notes.append(f"Sin posición para {e['codired']}.")
            continue
        if loc["level"] != "VERIFICADO":
            notes.append(f"{e['codired']} solo sitúa la provincia.")
        if not observed or observed[-1] != k:
            observed.append(k)
    if direction == "import" and "oci" not in observed:
        observed.insert(0, "oci")
        notes.append("Paso por OCI supuesto por aduanas u origen internacional.")
        assumed_oci = True
    else:
        assumed_oci = False
    if direction == "export":
        target = "cti"
        notes.append(
            "Exportación estimada hasta CTI Barajas. El tramo extranjero queda fuera del modelo."
        )
    if not observed:
        if target:
            nodes.append(target)
        return dict(
            nodes=nodes,
            legs=[],
            notes=notes + ["Sin origen localizable. No se calcula un recorrido."],
            observed=[],
        )
    nodes.append(observed[0])

    def connect(dest, past):
        start = nodes[-1]
        chain = path(cat.data["routes"], start, dest, product)
        if chain is None:
            notes.append(f"Sin enlace de {start} a {dest}. Revisa el catálogo.")
            nodes.append(dest)
            return
        for edge in chain:
            state = "proyectado"
            if past:
                state = "confirmado" if len(chain) == 1 else "intermedio inferido"
                if assumed_oci and "oci" in (start, dest):
                    state = "intermedio inferido"
            nodes.append(edge["to"])
            legs.append(dict(edge, state=state))

    for k in observed[1:]:
        connect(k, True)
    if target and not delivered(item):
        connect(target, False)
        if cp and direction != "export" and cat.centers[target].get("postal") != cp:
            notes.append(
                f"CP {cp} · sin ruta local registrada. El mapa termina en la referencia provincial o urbana. Continuación orientativa · UR/USE → destino, sin coordenadas verificadas."
            )
    if not target:
        notes.append("Sin destino reconocido. Puedes indicar un CP en el mapa.")
    last = item["events"][-1] if item["events"] else {}
    first = next((e for e in legs if e["state"] == "proyectado"), None)
    if first and last.get("at") and now >= last["at"]:
        age = (now - last["at"]).total_seconds() / 3600
        night = first["vehicle"] == "trailer_nocturno"
        if age <= 24 and (not night or now.hour >= 23 or now.hour < 5):
            first["state"] = "en tránsito estimado"
        elif age > 24:
            notes.append("Más de 24 h sin lecturas. Posición actual incierta.")
        else:
            notes.append("Fuera del turno nocturno estimado. Salida sin confirmar.")
    return dict(
        nodes=nodes,
        legs=legs,
        notes=list(dict.fromkeys(notes)),
        observed=[k for k in observed if not (assumed_oci and k == "oci")],
    )
