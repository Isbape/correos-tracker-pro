from difflib import unified_diff

from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHeaderView,
    QLineEdit,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from ui.widgets import JsonColors, box, label, pretty, row


def non_null(v):
    if isinstance(v, dict):
        return {k: non_null(x) for k, x in v.items() if x is not None}
    if isinstance(v, list):
        return [non_null(x) for x in v if x is not None]
    return v


class Inspector(QWidget):
    def __init__(self):
        super().__init__()
        v = box()
        self.setLayout(v)
        self.codes = label("Selecciona o importa una expedición.", "blue", True)
        v.addWidget(self.codes)
        self.table = QTableWidget(1, 6)
        self.table.setHorizontalHeaderLabels(
            [
                "Producto · 1–2",
                "Contrato · 3–8",
                "Serie · 9–15",
                "Bulto · 16–17",
                "CP · 18–22",
                "Control · 23",
            ]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setFixedHeight(86)
        v.addWidget(self.table)
        self.hide_null = QCheckBox("Ocultar nulos")
        self.show_diff = QCheckBox("Diff con la anterior")
        self.find = QLineEdit()
        self.find.setPlaceholderText("Buscar campo y pulsar Intro")
        v.addLayout(row(self.hide_null, self.show_diff, None, self.find))
        self.edit = QPlainTextEdit()
        self.edit.setReadOnly(True)
        self.colors = JsonColors(self.edit)
        v.addWidget(self.edit)
        self.doc = self.prev = None
        self.hide_null.toggled.connect(self.update_text)
        self.show_diff.toggled.connect(self.update_text)
        self.find.returnPressed.connect(self.search)

    def search(self):
        if not self.edit.find(self.find.text()):
            from PySide6.QtGui import QTextCursor

            self.edit.moveCursor(QTextCursor.Start)
            self.edit.find(self.find.text())

    def load(self, doc, item, prev):
        self.doc, self.prev = doc, prev
        raw = item["raw"]
        self.codes.setText(
            f"Etiqueta  {raw.get('shipmentCode') or '—'}     ·     Expedición  {raw.get('expeditionCode') or '—'}"
        )
        self.table.clearContents()
        if len(item["fields"]) == 6:
            for i, value in enumerate(item["fields"].values()):
                self.table.setItem(0, i, QTableWidgetItem(value))
        else:
            self.table.setItem(0, 0, QTableWidgetItem("Otro formato"))
        self.update_text()

    def update_text(self):
        def show(d):
            return pretty(non_null(d) if self.hide_null.isChecked() else d)

        s = show(self.doc)
        if self.show_diff.isChecked():
            if self.prev is None:
                s = "Primera instantánea. No hay otra anterior para comparar."
            else:
                s = (
                    "\n".join(
                        unified_diff(
                            show(self.prev).splitlines(),
                            s.splitlines(),
                            "anterior",
                            "actual",
                            lineterm="",
                        )
                    )
                    or "Sin diferencias."
                )
        self.edit.setPlainText(s)
