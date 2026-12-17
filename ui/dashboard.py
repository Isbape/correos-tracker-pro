import json
import re

from PySide6.QtWidgets import QCheckBox, QGridLayout, QWidget

from core.eta_estimator import estimate
from core.routing_engine import delivered, flag
from ui.widgets import box, button, card, clear, label, row, scroll


def yes(value):
    return "Sí" if value is True else "No" if value is False else "—"


class Dashboard(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        v = box()
        self.setLayout(v)
        self.campaign = QCheckBox("Campaña alta · +24 h de margen")
        self.campaign.toggled.connect(window.render)
        self.badge = label("", "badge", True)
        v.addLayout(row(self.badge, self.campaign))
        area, self.body = scroll()
        v.addWidget(area)

    def render(self, item, changes, cp, mode):
        clear(self.body)
        cat = self.window.cat
        raw = item["raw"]
        events = item["events"]
        last = events[-1] if events else {}
        code = next((e["codired"] for e in reversed(events) if e["codired"]), None)
        loc = cat.resolve(code)
        product = item["fields"]["Producto"]
        info = cat.data["products"].get(product, {})
        self.badge.setText("   ·   ".join(changes) or "Sin cambios respecto a la consulta anterior")
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(10)
        self.body.addLayout(grid)

        def tile(i, title, value, detail):
            w, l = card()
            l.addWidget(label(title, "muted"))
            l.addWidget(label(value, "value", True))
            l.addWidget(label(detail, "success" if detail == "VERIFICADO" else "blue", True))
            l.addStretch()
            grid.addWidget(w, 0, i)
            grid.setColumnStretch(i, 1)

        tile(
            0,
            "Producto  ·  " + product,
            info.get("name", "Sin identificar"),
            "Prioridad " + (info.get("priority") or "sin confirmar"),
        )
        tile(
            1,
            "Estado  ·  Fase " + str(last.get("phase", "—")) + "  /  " + str(last.get("colour", "—")),
            last.get("desPhase") or "Sin eventos",
            last.get("summaryText") or "—",
        )
        tile(2, "Último CODIRED", code or "Sin lectura", loc["level"] if code else "Pendiente")
        w, l = card("eta")
        src, window, notes = estimate(
            item,
            cat,
            campaign=self.campaign.isChecked(),
            cp=cp,
            mode=mode,
            holidays=self.window.config.get("holidays", []),
        )
        l.addLayout(
            row(label(src, "blue"), None, button("Ver recorrido  →", lambda: self.window.go(1), "text"))
        )
        l.addWidget(label(window, "value", True))
        postal = cp or item["fields"].get("CP", "")
        dest = cat.centers.get(cat.destination(postal), {})
        if dest and mode != "export":
            current = cat.centers.get(loc.get("center"), {}).get("province", "Origen pendiente")
            target = dest["name"] if dest.get("postal") else dest["province"] + " · " + postal
            l.addWidget(label(f"{current}   →   {target}", "blue", True))
        for note in notes:
            l.addWidget(
                label(note, "warn" if "superada" in note or "festivo" in note else "muted", True)
            )
        self.body.addWidget(w)
        modify = yes(flag(item, "modify", "callModify"))
        if (
            str(last.get("phase")) == "3"
            or "EN ENTREGA" in str(last.get("desPhase")).upper()
            or delivered(item)
        ):
            modify += " · verificar disponibilidad"
        customs = yes(flag(item, "customs", "callCustoms"))
        w, l = card(pad=12)
        l.addLayout(
            row(
                label(
                    f"Bulto  {raw.get('packageNumber') or '—'} / {raw.get('packagesTotal') or '—'}",
                    "blue",
                ),
                None,
                label("Modify  " + modify),
                None,
                label("Expedición  " + yes(flag(item, "modify", "isExpedition"))),
                None,
                label("Aduanas  " + customs),
            )
        )
        self.body.addWidget(w)
        error = raw.get("error")
        if isinstance(error, dict) and str(error.get("errorCode", "0")) != "0":
            self.body.addWidget(
                label(f"Correos · {error.get('errorCode')}  {error.get('errorDesc')}", "warn", True)
            )
        self.body.addLayout(
            row(
                label(f"Actividad   ·   {len(events)}", "section"),
                label(item["code"], "muted", True),
                None,
                button("Inspeccionar JSON  →", lambda: self.window.go(2), "text"),
            )
        )
        for note in item["notes"]:
            self.body.addWidget(label("ⓘ  " + note, "blue", True))
        for index, e in enumerate(events):
            latest = index == len(events) - 1
            w, l = card("latest" if latest else "card", pad=13)
            time = label(
                ("●   " if latest else "○   ") + str(e.get("eventTime") or "—"),
                "blue" if latest else "section",
            )
            l.addLayout(
                row(
                    time,
                    label(e.get("eventDate") or "—", "muted"),
                    None,
                    label(
                        f"{e.get('phase', '—')}  ·  {e.get('desPhase', '—')}  ·  {e.get('colour', '—')}",
                        "badge",
                    ),
                )
            )
            l.addWidget(
                label(
                    str(e.get("summaryText") or "Sin resumen")
                    + "   ·   "
                    + str(e.get("extendedText") or ""),
                    "",
                    True,
                )
            )
            k = e["codired"]
            if k:
                center = cat.resolve(k)
                l.addWidget(label(f"{k}   ·   {center['name']}   ·   {center['level']}", "blue", True))
                if center.get("notes"):
                    l.addWidget(label(center["notes"], "muted", True))
                if re.fullmatch("[0-9]{7}", k):
                    title = (
                        "Editar alias"
                        if center["level"] == "VERIFICADO"
                        else "Asignar nombre exacto a este CODIRED"
                    )
                    l.addLayout(
                        row(
                            button(title, lambda checked=False, c=k: self.window.alias(c), "text"), None
                        )
                    )
            for k in ("emisiones", "actionWeb", "actionWebParam"):
                if e.get(k) is not None:
                    l.addWidget(
                        label(k + "  ·  " + json.dumps(e[k], ensure_ascii=False), "muted", True)
                    )
            self.body.addWidget(w)
        self.body.addStretch()
