import json
import os
import re
import sys
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import (
    QLibraryInfo,
    QLocale,
    QSize,
    QThread,
    QTimer,
    QTranslator,
    QUrl,
    Signal,
)
from PySide6.QtGui import QDesktopServices, QFont, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QMainWindow,
    QMessageBox,
    QSizePolicy,
    QStackedWidget,
    QWidget,
)

from core.api_client import LOCATOR, Client
from core.centers_db import ROOT, Catalog, user_catalogs
from core.history import History
from core.parser import parse
from core.routing_engine import delivered
from ui.catalog import Editor
from ui.dashboard import Dashboard
from ui.inspector import Inspector
from ui.network import Network
from ui.notifications import Notifications
from ui.shipments import Shipments
from ui.style import theme
from ui.widgets import AliasDialog, Importer, box, button, label, row


class Query(QThread):
    result = Signal(object)
    failed = Signal(str)

    def __init__(self, parent, code):
        super().__init__(parent)
        self.client, self.config, self.code = parent.client, parent.config, code

    def run(self):
        try:
            self.result.emit(self.client.query(self.code, self.config))
        except Exception as exc:
            self.failed.emit(str(exc))


class Window(QMainWindow):
    def __init__(self, db=None, *, portable_home=None):
        super().__init__()
        self.setWindowTitle(
            "Correos Tracker Pro  ·  2.0.1" + ("  ·  Portable" if portable_home else "")
        )
        self.setWindowIcon(QIcon(str(ROOT / "ui/icon.svg")))
        self.resize(1210, 840)
        self.setMinimumSize(980, 650)
        if db is None:
            base = portable_home or (
                Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
                / "CorreosTrackerPro"
            )
            folder = user_catalogs(base)
            db = base / "history.sqlite3"
            self.connection_file = folder / "connection.json"
        else:
            folder = ROOT / "data"
            self.connection_file = folder / "connection.example.json"
        self.cat = Catalog(folder)
        self.config = {}
        self.load_config()
        self.history = History(db)
        self.client = Client()
        self.job = None
        self.dark = self.history.alerts.prefs.dark
        self.auto_timer = QTimer(self)
        self.auto_timer.timeout.connect(self.poll)
        self.poll_job = None
        self.poll_timer = QTimer(self)
        self.poll_timer.setSingleShot(True)
        self.poll_timer.timeout.connect(self.next_query)
        self.todo = []
        self.polling = False
        self.item = None
        self.cp = None
        self.mode = "auto"
        central = QWidget()
        self.setCentralWidget(central)
        root = box(True, 19, 12)
        central.setLayout(root)
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(205)
        root.addWidget(rail)
        nav = box(False, 7, 13)
        rail.setLayout(nav)
        nav.addSpacing(10)
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(32, 32))
        nav.addLayout(row(logo, label("Tracker", "brand"), label("PRO", "mark"), None))
        nav.addWidget(label("  Correos España     ·     2.0.1", "railnote"))
        nav.addSpacing(25)
        self.buttons = []
        self.titles = [
            "Seguimiento",
            "Mapa de red",
            "Datos y cambios",
            "Catálogos",
            "Mis envíos",
            "Avisos y ajustes",
        ]
        self.buttons = [None] * len(self.titles)
        for i, icon in [(4, "ship"), (0, "home"), (1, "map"), (2, "diff"), (3, "catalog"), (5, "bell")]:
            b = button("  " + self.titles[i], lambda checked=False, n=i: self.go(n), "nav")
            b.setIcon(QIcon(str(ROOT / f"ui/icons/{icon}.svg")))
            b.setIconSize(QSize(18, 18))
            b.setCheckable(True)
            self.buttons[i] = b
            nav.addWidget(b)
        nav.addStretch()
        nav.addWidget(button("Abrir ejemplo", self.example, "nav"))
        nav.addWidget(button("Localizador oficial  ↗", self.browser, "nav"))
        self.switch = button("Tema oscuro", self.toggle, "nav")
        nav.addWidget(self.switch)
        nav.addSpacing(8)
        self.notify_state = label("", "railnote")
        nav.addWidget(self.notify_state)
        nav.addWidget(label("Modo portátil" if portable_home else "Historial local", "railnote"))
        right = box(False, 13, 6)
        root.addLayout(right, 1)
        self.title = label("Seguimiento", "title")
        self.version = QComboBox()
        self.version.setMinimumWidth(210)
        self.version.currentIndexChanged.connect(self.version_selected)
        self.snapshot_label = label("Instantánea", "muted")
        right.addLayout(row(self.title, None, self.snapshot_label, self.version))
        self.search = QComboBox()
        self.search.setEditable(True)
        self.search.setCompleter(None)
        self.search.setInsertPolicy(QComboBox.NoInsert)
        self.search.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.search.setMinimumWidth(220)
        self.search.lineEdit().setPlaceholderText("Código de envío o expedición")
        self.search.lineEdit().returnPressed.connect(self.confirm_search)
        self.search.activated.connect(self.select)
        self.search.lineEdit().textEdited.connect(self.search_edited)
        self.fetch = button("Consultar / Actualizar", self.query, "primary")
        self.import_btn = button("Pegar JSON", self.import_dialog)
        right.addLayout(row(self.search, self.import_btn, self.fetch))
        self.pages = QStackedWidget()
        right.addWidget(self.pages, 1)
        self.dash = Dashboard(self)
        self.network = Network(self)
        self.inspector = Inspector()
        self.editor = Editor(self)
        self.shipments = Shipments(self)
        self.notifications = Notifications(self)
        for page in [
            self.dash,
            self.network,
            self.inspector,
            self.editor,
            self.shipments,
            self.notifications,
        ]:
            self.pages.addWidget(page)
        self.apply_theme()
        self.refresh_codes()
        if self.search.count():
            self.search.setCurrentIndex(0)
            self.select(0)
        else:
            self.example()
        self.go(0)
        self.schedule()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(60000)

    def load_config(self):
        try:
            config = json.loads(self.connection_file.read_text(encoding="utf-8-sig"))
            if not isinstance(config, dict) or not isinstance(config.get("holidays", []), list):
                raise ValueError("Revisa la configuración y la lista de festivos.")
            self.config = config
            return True
        except Exception as exc:
            QMessageBox.warning(self, "connection.json", str(exc))
            return False

    def tick(self):
        if self.pages.currentIndex() in (0, 1) and self.item:
            self.render()

    def go(self, n):
        self.title.setText(self.titles[n])
        for i, b in enumerate(self.buttons):
            b.setChecked(i == n)
        for element in (self.snapshot_label, self.version, self.search, self.import_btn, self.fetch):
            element.setVisible(n in (0, 1, 2))
        self.pages.setCurrentIndex(n)
        if n == 4:
            self.shipments.render()
        if n == 1:
            QTimer.singleShot(60, self.network.send)

    def toggle(self):
        self.dark = not self.dark
        try:
            self.history.alerts.save(replace(self.history.alerts.prefs, dark=self.dark))
        except OSError:
            self.statusBar().showMessage("El tema solo cambiará en esta sesión.", 3000)
        self.apply_theme()
        self.render()

    def apply_theme(self):
        self.setStyleSheet(theme(self.dark))
        self.switch.setText("Tema claro" if self.dark else "Tema oscuro")
        self.inspector.colors.dark = self.dark
        self.inspector.colors.rehighlight()

    def refresh_codes(self):
        self.search.clear()
        self.search.addItems(self.history.codes())
        self.search.setCurrentIndex(-1)

    def example(self):
        doc = json.loads((ROOT / "examples/zaragoza.json").read_text(encoding="utf8"))
        self.version.blockSignals(True)
        self.version.clear()
        self.version.addItem("Ejemplo · sin guardar")
        self.version.blockSignals(False)
        self.search.setCurrentIndex(-1)
        self.search.clearEditText()
        self.show_item(doc, parse(doc)[0], None, ["Demostración con datos ficticios"])
        self.go(0)

    def search_edited(self, text):
        if self.item:
            self.title.setToolTip("Viendo " + self.item["code"])
            self.statusBar().showMessage(
                "Vista actual · "
                + self.item["code"]
                + "     |     Pulsa Intro para abrir el código escrito.",
                5500,
            )

    def confirm_search(self):
        i = self.search.findText(self.search.currentText().strip())
        if i >= 0:
            self.select(i)
        elif self.search.currentText().strip():
            self.query()

    def select(self, i):
        if i < 0:
            return
        self.current = self.search.itemText(i)
        self.version.blockSignals(True)
        self.version.clear()
        for uid, stamp, idx in self.history.versions(self.current):
            self.version.addItem(f"#{uid}   ·   {stamp[:19].replace('T', ' ')}")
        self.version.blockSignals(False)
        self.version_selected(0)

    def version_selected(self, i):
        if i >= 0:
            self.show_item(*self.history.view(self.current, i))

    def show_item(self, doc, item, prev, changes):
        self.item = item
        self.title.setToolTip(item["code"])
        self.changes = changes
        self.network.cp.clear()
        self.network.mode.setCurrentIndex(0)
        self.cp = None
        self.mode = "auto"
        self.inspector.load(doc, item, prev)
        self.render()

    def recalculate(self):
        cp = self.network.cp.text().strip()
        if cp and (not re.fullmatch("[0-9]{5}", cp) or not self.cat.hub(cp)):
            QMessageBox.warning(self, "Destino", "Introduce un CP español de cinco cifras.")
            return
        self.cp = cp or None
        self.mode = self.network.mode.currentData()
        self.render()

    def render(self):
        if self.item:
            self.dash.render(self.item, self.changes, self.cp, self.mode)
            self.network.render(self.item, self.cp, self.mode)

    def alias(self, code):
        if AliasDialog(self, code).exec():
            self.editor.reload()
            self.render()

    def browser(self):
        QDesktopServices.openUrl(QUrl(LOCATOR))

    def import_dialog(self, checked=False, error=""):
        Importer(self, error).exec()

    def ingest(self, doc):
        uid, items = self.history.save(doc)
        self.notifications.pump()
        if not items:
            QMessageBox.information(
                self, "Sin resultados", f"Respuesta #{uid} guardada sin bultos. Revisa el código."
            )
            return
        requested = self.search.currentText().strip()
        preferred = requested if requested in {i["code"] for i in items} else items[0]["code"]
        self.refresh_codes()
        index = self.search.findText(preferred)
        self.search.setCurrentIndex(index)
        self.select(index)
        self.go(0)
        self.statusBar().showMessage(
            f"Instantánea #{uid} guardada · {len(items)} bulto(s) en el selector", 4000
        )

    def query(self):
        if self.job and self.job.isRunning():
            return
        code = self.search.currentText().strip()
        if not code:
            self.search.setFocus()
            self.statusBar().showMessage("Escribe un código para consultar Correos.", 4000)
            return
        if not self.load_config():
            return
        # Para refrescar un bulto, consultar la expedición y conservar su selección.
        if self.item and code == self.item["code"]:
            code = self.item["raw"].get("expeditionCode") or code
        self.job = Query(self, code)
        self.fetch.setEnabled(False)
        self.fetch.setText("Consultando…")
        self.job.result.connect(self.received)
        self.job.failed.connect(self.fallback)
        self.job.finished.connect(self.finished)
        self.job.start()

    def received(self, data):
        try:
            self.ingest(data)
        except Exception as exc:
            self.fallback(str(exc))

    def fallback(self, msg):
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Consulta de seguimiento")
        dialog.setIcon(QMessageBox.Warning)
        dialog.setText(str(msg))
        retry = dialog.addButton("Reintentar", QMessageBox.AcceptRole)
        browser = dialog.addButton("Localizador oficial", QMessageBox.ActionRole)
        dialog.addButton("Cerrar", QMessageBox.RejectRole)
        dialog.exec()
        if dialog.clickedButton() is retry:
            QTimer.singleShot(0, self.query)
        elif dialog.clickedButton() is browser:
            self.browser()

    def finished(self):
        self.fetch.setEnabled(True)
        self.fetch.setText("Consultar / Actualizar")

    def schedule(self):
        opts = self.history.alerts.prefs
        self.auto_timer.stop()
        if opts.auto:
            self.auto_timer.start(opts.minutes * 60_000)

    def poll(self):
        if self.polling or not self.load_config():
            return
        codes = {}
        for code in self.history.codes():
            _, item, _, _ = self.history.view(code)
            if not delivered(item):
                query = str(item["raw"].get("expeditionCode") or code)
                codes[query] = True
        self.todo = list(codes)
        self.polling = True
        self.poll_success = 0
        self.poll_errors = 0
        self.notifications.sync.setEnabled(False)
        self.shipments.update_all.setEnabled(False)
        self.next_query()

    def next_query(self):
        if not self.todo:
            self.polling = False
            self.notifications.sync.setEnabled(True)
            self.shipments.update_all.setEnabled(True)
            from datetime import datetime

            report = f"{datetime.now():%H:%M}   ·   {self.poll_success} expediciones revisadas   ·   {self.poll_errors} con error"
            if self.poll_errors:
                report += ". Consulta manualmente las que requieren validación."
            self.notifications.report.setText(report)
            self.statusBar().showMessage(report, 6000)
            return
        self.notifications.report.setText(f"Consultando Correos…   ·   {len(self.todo)} pendientes")
        self.poll_job = Query(self, self.todo.pop(0))
        self.poll_job.client = Client()
        self.poll_job.result.connect(self.store_update)
        self.poll_job.failed.connect(self.poll_failed)
        self.poll_job.finished.connect(self.end_query)
        self.poll_job.start()

    def poll_failed(self, msg):
        self.poll_errors += 1
        self.statusBar().showMessage("Revisión automática · " + msg, 4000)

    def store_update(self, doc):
        try:
            if not doc.get("shipment") or all(
                isinstance(p.get("error"), dict) and str(p["error"].get("errorCode", "0")) != "0"
                for p in doc["shipment"]
            ):
                self.poll_failed("Sin resultados.")
                return
            _, items = self.history.save(doc)
            self.notifications.pump()
            self.poll_success += 1
            text = self.search.currentText()
            codes = {p["code"] for p in items}
            for c in codes:
                if self.search.findText(c) < 0:
                    self.search.addItem(c)
            if self.version.currentText().startswith("#") and self.item["code"] in codes:
                old = self.version.currentText()
                previous = self.version.currentIndex()
                self.select(self.search.findText(self.item["code"]))
                if previous > 0:
                    self.version.setCurrentIndex(self.version.findText(old))
            if self.search.currentText() != text:
                self.search.setEditText(text)
            if self.pages.currentIndex() == 4:
                self.shipments.render()
        except (ValueError, TypeError, OSError) as exc:
            self.poll_failed(str(exc))

    def end_query(self):
        self.poll_job.client.session.close()
        self.poll_job.deleteLater()
        self.poll_job = None
        self.poll_timer.start(1800 if self.todo else 0)

    def closeEvent(self, event):
        if self.poll_job or self.notifications.working:
            self.todo.clear()
            self.statusBar().showMessage(
                "Finalizando la operación actual. Vuelve a cerrar en unos segundos."
            )
            event.ignore()
            return
        if self.job and self.job.isRunning():
            self.statusBar().showMessage("Espera a que termine la consulta para cerrar.")
            event.ignore()
            return
        self.poll_timer.stop()
        self.timer.stop()
        self.auto_timer.stop()
        self.notifications.queue_timer.stop()
        self.client.session.close()
        self.history.db.close()
        super().closeEvent(event)


def main(portable_home=None):
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    translator = QTranslator()
    if translator.load(
        QLocale("es_ES"), "qtbase", "_", QLibraryInfo.path(QLibraryInfo.TranslationsPath)
    ):
        app.installTranslator(translator)
    try:
        if portable_home:
            from PySide6.QtWebEngineCore import QWebEngineProfile

            portable_home.mkdir(exist_ok=True, parents=True)
            profile = QWebEngineProfile.defaultProfile()
            profile.setCachePath(str(portable_home / "cache"))
            profile.setPersistentStoragePath(str(portable_home / "web"))
        win = Window(portable_home=portable_home)
        screen = app.primaryScreen().availableGeometry()
        win.resize(min(screen.width() - 30, 1210), min(screen.height() - 56, 840))
        win.show()
        if "--actualizar" in sys.argv[1:]:
            QTimer.singleShot(500, win.poll)
    except PermissionError as exc:
        message = (
            "Mueve el ejecutable a una carpeta con permiso de escritura." if portable_home else str(exc)
        )
        QMessageBox.critical(None, "No se puede escribir en esta carpeta", message)
        return 1
    except Exception as exc:
        QMessageBox.critical(None, "No se pudo iniciar Correos Tracker Pro", str(exc))
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
