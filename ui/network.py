import json
from html import escape

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QComboBox, QLineEdit, QSplitter, QTextBrowser, QWidget

from core.centers_db import ROOT
from core.routing_engine import route
from ui.widgets import box, button, label, row


class MapPage(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, main):
        if url.toString() == "https://www.openstreetmap.org/copyright":
            QDesktopServices.openUrl(url)
            return False
        return url.isLocalFile() or url.toString() == "about:blank"


class Network(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.ready = False
        self.payload = None
        v = box()
        self.setLayout(v)
        self.cp = QLineEdit()
        self.cp.setPlaceholderText("CP opcional")
        self.cp.setMaxLength(5)
        self.cp.setMaximumWidth(110)
        self.mode = QComboBox()
        for title, mode in [
            ("Automático", "auto"),
            ("Importación", "import"),
            ("Exportación", "export"),
        ]:
            self.mode.addItem(title, mode)
        v.addLayout(
            row(
                label("Destino"),
                self.cp,
                self.mode,
                button("Aplicar", window.recalculate),
                None,
                label("Coordenadas y enlaces aproximados", "muted"),
            )
        )
        self.cp.returnPressed.connect(window.recalculate)
        split = QSplitter(Qt.Vertical)
        self.web = QWebEngineView()
        self.web.setPage(MapPage(self.web))
        profile = self.web.page().profile()
        profile.setHttpUserAgent("CorreosTrackerPro/2.0 (Windows; Leaflet desktop map)")
        profile.setHttpCacheMaximumSize(128 * 1024 * 1024)
        self.web.settings().setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, True)
        self.web.setMinimumHeight(245)
        self.web.loadFinished.connect(self.loaded)
        self.web.setUrl(QUrl.fromLocalFile(str(ROOT / "ui/map/index.html")))
        split.addWidget(self.web)
        self.detail = QTextBrowser()
        self.detail.setMinimumHeight(95)
        split.addWidget(self.detail)
        split.setSizes([470, 155])
        v.addWidget(split)
        v.addWidget(
            label(
                "● Verde · lecturas en ambos extremos     ━ Naranja · tránsito estimado     ┄ Azul · proyección o enlace inferido",
                "muted",
                True,
            )
        )

    def loaded(self, ok):
        self.ready = ok
        if ok:
            self.send()
        else:
            self.detail.setPlainText(
                "No se pudo cargar el mapa local. Comprueba los archivos de ui/map."
            )

    def send(self):
        if self.ready and self.payload:
            self.web.page().runJavaScript(
                "draw(JSON.parse(" + json.dumps(json.dumps(self.payload)) + "))"
            )

            if self.isVisible() and not getattr(self.window, "offline_test", False):
                self.web.page().runJavaScript("openMap()")

    def render(self, item, cp, mode):
        cat = self.window.cat
        plan = (
            route(item, cat, cp=cp, mode=mode)
            if item
            else dict(nodes=[], legs=[], notes=[], observed=[])
        )
        payload = dict(
            centers=cat.centers,
            aliases=cat.data["codired_overrides"],
            routes=cat.data["routes"],
            plan=plan,
            dark=self.window.dark,
        )
        if self.payload == payload:
            return
        self.payload = payload
        self.send()

        def name(key):
            return escape(cat.centers[key]["name"])

        text = "<b>" + " &nbsp; → &nbsp; ".join(name(k) for k in plan["nodes"]) + "</b><br>"
        for i, e in enumerate(plan["legs"], 1):
            color = {"confirmado": "#0da57d", "en tránsito estimado": "#ec8a16"}.get(
                e["state"], "#5790db"
            )
            text += f"""<br><span style="color:{color}">●</span> &nbsp; {i} &nbsp; <b>{name(e["to"])}</b> &nbsp; · &nbsp; {escape(e["state"])}"""
            text += f" · {escape(e['vehicle'].replace('_', ' '))} · {escape(e['corridor'])}"
        text += "<br>" + "<br>".join(map(escape, plan["notes"]))
        text += "<br>Solo se observan lecturas. El vehículo y el recorrido entre puntos son hipótesis."
        self.detail.setHtml(text)
