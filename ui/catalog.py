import json

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QSplitter,
    QWidget,
)

from core.centers_db import FILES, LAYERS
from ui.widgets import box, button, clear, label, row, scroll

TEMPLATES = {
    "centers": dict(
        name="",
        type="UR",
        province="",
        prefixes=[],
        area="",
        coords=[],
        notes="",
        postal="",
        rural=False,
    ),
    "codired_overrides": dict(center="", name="", type="", notes=""),
    "products": dict(name="", priority="", hours=None),
    "routes": {
        "from": "",
        "to": "",
        "layer": "comarcal_ur",
        "vehicle": "furgoneta_use",
        "corridor": "",
        "priority_support": ["PK", "PQ"],
        "cost": 1,
        "editable_schedule": None,
    },
}
TITLES = {
    "name": "Nombre",
    "type": "Tipo",
    "province": "Provincia",
    "area": "Área territorial",
    "prefixes": "Prefijos · lista JSON",
    "coords": "[Latitud, longitud]",
    "notes": "Notas",
    "postal": "CP específico",
    "rural": "Rural · true / false",
    "center": "Centro",
    "priority": "Prioridad",
    "hours": "Horas · [mín, máx] o null",
    "from": "Origen",
    "to": "Destino",
    "layer": "Capa",
    "vehicle": "Vehículo",
    "corridor": "Corredor",
    "priority_support": "Productos · lista JSON",
    "cost": "Coste relativo",
    "editable_schedule": "Horario · JSON o null",
}


class Editor(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.cat = window.cat
        outer = box()
        self.setLayout(outer)
        self.group = QComboBox()
        self.group.addItems(["Centros", "CODIRED", "Productos", "Rutas dirigidas"])
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filtrar catálogo…")
        outer.addLayout(row(self.group, self.search, button("+ Nuevo", self.new, "primary")))
        split = QSplitter()
        outer.addWidget(split)
        self.list = QListWidget()
        split.addWidget(self.list)
        page, self.formbox = scroll()
        split.addWidget(page)
        split.setSizes([350, 520])
        outer.addLayout(
            row(
                label("Los cambios se guardan en tu perfil de Windows.", "muted"),
                None,
                button("Eliminar", self.delete),
                button("Guardar cambios", self.save, "primary"),
            )
        )
        self.group.currentIndexChanged.connect(self.reload)
        self.search.textChanged.connect(self.reload)
        self.list.currentRowChanged.connect(self.select)
        self.reload()

    def reload(self, *_, focus=None):
        self.kind = FILES[self.group.currentIndex()]
        self.data = self.cat.data[self.kind]
        self.list.blockSignals(True)
        self.list.clear()
        index = 0
        for key, d in enumerate(self.data) if self.kind == "routes" else self.data.items():
            if self.kind == "routes":
                title = (
                    " → ".join(self.cat.centers[d[k]]["name"] for k in ("from", "to"))
                    + "\n"
                    + d["layer"]
                )
            else:
                title = f"{key}   ·   {d['name']}"
            if self.search.text().casefold() not in (title + str(d)).casefold():
                continue
            if key == focus:
                index = self.list.count()
            it = QListWidgetItem(title)
            it.setData(Qt.UserRole, key)
            it.setToolTip(title)
            self.list.addItem(it)
        self.list.blockSignals(False)
        if self.list.count():
            self.list.setCurrentRow(index)
        else:
            self.new()

    def new(self):
        self.list.setCurrentRow(-1)
        self.select(-1)

    def select(self, i):
        clear(self.formbox)
        self.key = self.list.item(i).data(Qt.UserRole) if i >= 0 else None
        self.formbox.addWidget(
            label("Nuevo registro" if self.key is None else "Editar registro", "section")
        )
        form = QFormLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(9)
        self.formbox.addLayout(form)
        self.inputs = {}
        if self.kind != "routes":
            self.keyfield = QLineEdit(self.key or "")
            self.keyfield.setReadOnly(self.key is not None)
            form.addRow(
                {"centers": "ID del nodo", "products": "Prefijo", "codired_overrides": "CODIRED"}[
                    self.kind
                ],
                self.keyfield,
            )
        self.template = TEMPLATES[self.kind]
        obj = {**self.template, **(self.data[self.key] if self.key is not None else {})}
        for field, value in obj.items():
            if field in ("from", "to", "center", "layer"):
                w = QComboBox()
                if field == "layer":
                    for k in LAYERS:
                        w.addItem(k, k)
                else:
                    for k, c in sorted(self.cat.centers.items()):
                        w.addItem(k + " · " + c["name"], k)
                w.setCurrentIndex(w.findData(value))
            else:
                literal = isinstance(self.template.get(field, value), str)
                w = QLineEdit(str(value) if literal else json.dumps(value, ensure_ascii=False))
                w.setProperty("literal", literal)
            form.addRow(TITLES.get(field, field), w)
            self.inputs[field] = w
        if self.kind == "routes":
            self.formbox.addWidget(
                label(
                    'Usa un coste positivo. Horario opcional, por ejemplo {"tipo":"estimado","franja":"noche"}. Cada sentido se registra por separado.',
                    "muted",
                    True,
                )
            )
        self.formbox.addStretch()

    def commit(self, data, key):
        self.cat.save(self.kind, data)
        self.search.clear()
        self.reload(focus=key)
        self.window.render()
        self.window.statusBar().showMessage("Catálogo guardado", 3500)

    def save(self):
        try:
            obj = {}
            for field, w in self.inputs.items():
                if isinstance(w, QComboBox):
                    obj[field] = w.currentData()
                else:
                    s = w.text().strip()
                    obj[field] = s if w.property("literal") else json.loads(s)
            data = self.data.copy()
            if self.kind == "routes":
                key = self.key if self.key is not None else len(data)
                data[key : key + 1] = [obj]
            else:
                key = self.keyfield.text().strip()
                if self.key is None and key in data:
                    raise ValueError("Esta clave ya existe.")
                data[key] = obj
            self.commit(data, key)
        except Exception as exc:
            QMessageBox.warning(self, "Revisa el registro", str(exc))

    def delete(self):
        if (
            self.key is not None
            and QMessageBox.question(self, "Eliminar registro", "¿Eliminar el registro seleccionado?")
            == QMessageBox.Yes
        ):
            try:
                data = self.data.copy()
                del data[self.key]
                self.commit(data, None)
            except Exception as exc:
                QMessageBox.warning(self, "Registro necesario", str(exc))
