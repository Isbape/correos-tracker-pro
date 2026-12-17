import json
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QSyntaxHighlighter
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


def box(horizontal=False, gap=10, pad=0):
    layout = QHBoxLayout() if horizontal else QVBoxLayout()
    layout.setContentsMargins(pad, pad, pad, pad)
    layout.setSpacing(gap)
    return layout


def row(*items):
    layout = box(True)
    for w in items:
        if w is None:
            layout.addStretch()
        else:
            layout.addWidget(w)
    return layout


def label(text="", name="", wrap=False):
    w = QLabel(str(text))
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(wrap)
    w.setObjectName(name)
    w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return w


def button(title, slot, kind=""):
    w = QPushButton(title)
    w.setObjectName(kind)
    w.setCursor(Qt.PointingHandCursor)
    w.clicked.connect(slot)
    return w


def card(name="card", pad=15):
    widget = QFrame()
    widget.setObjectName(name)
    layout = box(False, 5, pad)
    widget.setLayout(layout)
    return widget, layout


def scroll():
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    content = QWidget()
    area.setWidget(content)
    content.setObjectName("surface")
    layout = box()
    content.setLayout(layout)
    return area, layout


def clear(layout):
    while layout.count():
        it = layout.takeAt(0)
        if it.widget():
            it.widget().hide()
            it.widget().deleteLater()
        elif it.layout():
            clear(it.layout())


def pretty(data):
    return json.dumps(data, ensure_ascii=False, indent=2)


class JsonColors(QSyntaxHighlighter):
    def __init__(self, editor):
        super().__init__(editor.document())
        self.dark = False

    def highlightBlock(self, text):
        for m in re.finditer(r'"(?:\\.|[^"\\])*"|\b(?:true|false|null|-?\d+(?:\.\d+)?)\b', text):
            color = (
                ("#89bcff" if self.dark else "#175eb4")
                if text[m.end() :].lstrip().startswith(":")
                else ("#62dbbc" if self.dark else "#087761")
                if m[0][0] == '"'
                else ("#edacff" if self.dark else "#9952ac")
            )
            self.setFormat(
                len(text[: m.start()].encode("utf-16-le")) // 2,
                len(m[0].encode("utf-16-le")) // 2,
                QColor(color),
            )


class Importer(QDialog):
    def __init__(self, parent, error=""):
        super().__init__(parent)
        self.setWindowTitle("Importar seguimiento")
        self.resize(690, 500)
        v = box(pad=18)
        self.setLayout(v)
        v.addWidget(label("Respuesta del localizador", "title"))
        if error:
            v.addWidget(label(error, "warn", True))
        v.addWidget(
            label(
                "Pega el JSON de «envios» desde Red → Fetch/XHR → Respuesta, o abre un archivo local.",
                "muted",
                True,
            )
        )
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText('{ "shipment": [ … ] }')
        v.addWidget(self.edit)
        v.addLayout(
            row(
                button("Abrir archivo…", self.read),
                button("Localizador oficial ↗", parent.browser),
                None,
                button("Cancelar", self.reject),
                button("Importar", self.submit, "primary"),
            )
        )

    def read(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar respuesta", "", "JSON (*.json *.txt);;Todos (*)"
        )
        if path:
            try:
                with open(path, encoding="utf-8-sig") as f:
                    self.edit.setPlainText(f.read())
            except Exception as exc:
                QMessageBox.warning(self, "Error de lectura", str(exc))

    def submit(self):
        try:
            self.parent().ingest(json.loads(self.edit.toPlainText().strip().lstrip("\ufeff")))
            self.accept()
        except Exception as exc:
            QMessageBox.warning(self, "Revisa la respuesta", str(exc))


class AliasDialog(QDialog):
    def __init__(self, parent, code):
        super().__init__(parent)
        self.setWindowTitle("Asignar nombre exacto a este CODIRED")
        self.resize(510, 280)
        self.cat = parent.cat
        self.code = code
        v = box(pad=20)
        self.setLayout(v)
        v.addWidget(label(code, "title"))
        form = QFormLayout()
        v.addLayout(form)
        self.combo = QComboBox()
        for k, c in sorted(self.cat.centers.items()):
            self.combo.addItem(f"{k}  ·  {c['name']}", k)
        self.name, self.kind, self.notes = QLineEdit(), QLineEdit(), QLineEdit()
        for title, w in [
            ("Nodo del mapa", self.combo),
            ("Nombre", self.name),
            ("Tipo", self.kind),
            ("Notas", self.notes),
        ]:
            form.addRow(title, w)
        self.combo.currentIndexChanged.connect(self.fill)
        loc = self.cat.resolve(code)
        self.combo.setCurrentIndex(self.combo.findData(loc["center"]))
        self.fill()
        if loc["level"] == "VERIFICADO":
            self.name.setText(loc["name"])
            self.kind.setText(loc["type"])
            self.notes.setText(loc.get("notes", ""))
        v.addWidget(
            label("La asignación quedará marcada como verificada por ti en este equipo.", "muted", True)
        )
        v.addLayout(
            row(None, button("Cancelar", self.reject), button("Guardar alias", self.save, "primary"))
        )

    def fill(self):
        c = self.cat.centers.get(self.combo.currentData(), {})
        self.name.setText(c.get("name", ""))
        self.kind.setText(c.get("type", ""))

    def save(self):
        a = dict(
            name=self.name.text().strip(),
            type=self.kind.text().strip(),
            center=self.combo.currentData(),
            notes=self.notes.text(),
        )
        try:
            self.cat.save("codired_overrides", {**self.cat.data["codired_overrides"], self.code: a})
            self.accept()
        except Exception as exc:
            QMessageBox.warning(self, "No se ha guardado", str(exc))
