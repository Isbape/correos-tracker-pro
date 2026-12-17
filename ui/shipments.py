from PySide6.QtWidgets import QComboBox, QLineEdit, QWidget

from core.routing_engine import delivered
from ui.widgets import box, button, card, clear, label, row, scroll


class Shipments(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        v = box()
        self.setLayout(v)
        self.summary = label("", "blue", True)
        v.addWidget(self.summary)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar por etiqueta, expedición, estado o destino")
        self.filter = QComboBox()
        self.filter.addItems(["Todos", "En curso", "Entregados"])
        self.update_all = button("Revisar ahora", window.poll, "primary")
        v.addLayout(row(self.search, self.filter, self.update_all))
        page, self.list = scroll()
        v.addWidget(page)
        self.search.textChanged.connect(self.render)
        self.filter.currentIndexChanged.connect(self.render)

    def render(self):
        clear(self.list)
        history = self.window.history
        codes = history.codes()
        complete = shown = 0
        for code in codes:
            _, p, _, _ = history.view(code)
            done = delivered(p)
            complete += int(done)
            cp = p["fields"].get("CP", "")
            cat = self.window.cat
            dest = cat.centers.get(cat.destination(cp), {})
            target = dest.get("name" if dest.get("postal") else "province", "Destino sin identificar")
            last = p["events"][-1] if p["events"] else {}
            status = last.get("desPhase") or last.get("summaryText") or "Sin eventos"
            exp = p["raw"].get("expeditionCode") or ""
            if self.filter.currentIndex() == (1 if done else 2):
                continue
            if self.search.text().casefold() not in f"{code} {cp} {exp} {status} {target}".casefold():
                continue
            shown += 1
            w, l = card()
            stamp = history.versions(code)[0][1]
            l.addLayout(
                row(label(code, "section", True), None, label(status, "success" if done else "badge"))
            )
            l.addLayout(
                row(
                    label(
                        f"{target}   ·   Última consulta {stamp[8:10]}/{stamp[5:7]} a las {stamp[11:16]}",
                        "muted",
                        True,
                    ),
                    None,
                    button("Abrir seguimiento  →", lambda checked=False, c=code: self.open(c), "text"),
                )
            )
            self.list.addWidget(w)
        self.summary.setText(
            f"Guardados  ·  {len(codes)}          En curso  ·  {len(codes) - complete}          Entregados  ·  {complete}"
        )
        if not shown:
            w, l = card(pad=24)
            l.addWidget(
                label(
                    "Todavía no hay envíos guardados" if not codes else "Sin coincidencias", "section"
                )
            )
            l.addWidget(
                label(
                    "Consulta un código o importa el JSON del localizador para añadir el envío."
                    if not codes
                    else "Cambia el filtro o la búsqueda.",
                    "muted",
                    True,
                )
            )
            if not codes:
                l.addLayout(
                    row(
                        button("Pegar JSON", self.window.import_dialog),
                        button("Consultar por código", self.locate, "primary"),
                        None,
                    )
                )
            self.list.addWidget(w)
        self.list.addStretch()

    def locate(self):
        self.window.go(0)
        self.window.search.setFocus()

    def open(self, code):
        self.window.refresh_codes()
        i = self.window.search.findText(code)
        self.window.search.setCurrentIndex(i)
        self.window.select(i)
        self.window.go(0)
