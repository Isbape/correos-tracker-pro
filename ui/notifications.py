from PySide6.QtCore import QThread, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QWidget,
)

from core.alerts import Settings, publish
from ui.widgets import box, button, card, label, row, scroll


class Sender(QThread):
    def __init__(self, parent, prefs, task):
        super().__init__(parent)
        self.prefs = prefs
        self.id, self.title, self.message = task
        self.error = ""

    def run(self):
        try:
            publish(self.prefs, self.title, self.message)
        except ValueError as exc:
            self.error = str(exc)
        except Exception:
            self.error = "Error al enviar el aviso."


class Notifications(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.store = window.history.alerts
        self.sender = None
        self.working = False
        self.queue_timer = QTimer(self)
        self.queue_timer.setSingleShot(True)
        self.queue_timer.timeout.connect(self.pump)
        p = self.store.prefs
        layout = box()
        self.setLayout(layout)
        area, v = scroll()
        layout.addWidget(area)
        self.status = label(
            self.store.error
            or "Configura tu suscripción y prueba el envío antes de activar los avisos.",
            "muted",
            True,
        )
        self.counts = label("", "badge")
        self.retry = button("Reintentar fallidos", self.repeat)
        v.addLayout(row(self.counts, None, self.retry))
        w, l = card(pad=18)
        l.addLayout(row(label("Notificaciones ntfy", "section"), None, label("01", "blue")))
        l.addWidget(
            label(
                "Recibe un aviso al añadir un bulto y otro si cambia su actividad, entrega prevista, Modify o aduanas.",
                "muted",
                True,
            )
        )
        self.enabled = QCheckBox("Activar notificaciones")
        self.enabled.setChecked(p.enabled)
        self.server = QLineEdit(p.server)
        self.topic = QLineEdit(p.topic)
        self.topic.setPlaceholderText("Tema de tu suscripción")
        self.token = QLineEdit(p.token)
        self.token.setEchoMode(QLineEdit.Password)
        self.token.setPlaceholderText("Opcional · token de acceso de ntfy")
        self.server.textEdited.connect(lambda _: self.token.clear())
        self.full = QCheckBox("Incluir el código de seguimiento completo")
        self.full.setChecked(p.full)
        form = QFormLayout()
        form.setVerticalSpacing(9)
        for name, control in [("Servidor", self.server), ("Tema", self.topic), ("Token", self.token)]:
            form.addRow(name, control)
        l.addSpacing(6)
        l.addLayout(form)
        l.addWidget(self.enabled)
        l.addWidget(self.full)
        l.addWidget(
            label(
                "Por defecto se muestran solo los últimos cuatro caracteres. Utiliza un tema privado. Windows protege la configuración con tu cuenta.",
                "muted",
                True,
            )
        )
        v.addWidget(w)
        w, l = card(pad=18)
        l.addLayout(row(label("Consulta automática", "section"), None, label("02", "blue")))
        self.auto = QCheckBox("Revisar envíos sin entregar")
        self.auto.setChecked(p.auto)
        self.interval = QComboBox()
        for minutes in (15, 30, 60, 120, 360):
            self.interval.addItem(f"Cada {minutes} min", minutes)
        self.interval.setCurrentIndex(self.interval.findData(p.minutes))
        self.sync = button("Revisar ahora", window.poll)
        l.addLayout(row(self.auto, None, self.interval, self.sync))
        self.report = label(
            "Las consultas se realizan mientras la aplicación esté abierta. Se excluye el ejemplo sin guardar.",
            "muted",
            True,
        )
        l.addWidget(self.report)
        v.addWidget(w)
        v.addStretch()
        layout.addWidget(self.status)
        self.test = button("Enviar prueba", self.test_message)
        self.apply = button("Guardar ajustes", self.save, "primary")
        layout.addLayout(row(self.test, None, self.apply))
        self.refresh()
        self.queue_timer.start(500)

    def preferences(self):
        return Settings(
            self.server.text().strip().rstrip("/"),
            self.topic.text().strip(),
            self.token.text().strip(),
            self.enabled.isChecked(),
            self.auto.isChecked(),
            self.interval.currentData(),
            self.full.isChecked(),
            self.window.dark,
        )

    def save(self):
        try:
            self.store.save(self.preferences())
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Revisa los ajustes", str(exc))
            return
        self.window.schedule()
        self.status.setText(
            "Ajustes guardados. Se aplicarán a las siguientes consultas e importaciones."
        )
        self.refresh()
        self.pump()

    def refresh(self):
        c = self.store.counts()
        self.counts.setText(
            f"{c.get('sent', 0)} enviados     /     {c.get('pending', 0)} pendientes     /     {c.get('failed', 0)} fallidos"
        )
        self.retry.setVisible(bool(c.get("failed")))
        for ctrl in (self.test, self.apply, self.retry):
            ctrl.setEnabled(not self.working)
        if hasattr(self.window, "notify_state"):
            self.window.notify_state.setText(
                "●  Avisos con errores"
                if c.get("failed")
                else "●  ntfy activo"
                if self.store.prefs.enabled
                else "○  ntfy desactivado"
            )

    def test_message(self):
        try:
            p = self.preferences()
            p.validate(testing=True)
            self.send(
                p, (None, "Correos Tracker Pro", "Aviso de prueba. La conexión con ntfy funciona.")
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Revisa los ajustes", str(exc))

    def repeat(self):
        self.store.retry()
        self.pump()

    def pump(self):
        if not self.working:
            task = self.store.pending()
            if task:
                self.send(self.store.prefs, task)
            else:
                self.refresh()

    def send(self, p, task):
        self.working = True
        self.status.setText("Enviando a ntfy…")
        self.refresh()
        self.sender = Sender(self, p, task)
        self.sender.finished.connect(self.finished)
        self.sender.start()

    def finished(self):
        job = self.sender
        self.working = False
        if job.id is not None:
            self.store.complete(job.id, not job.error)
        self.status.setText(
            job.error
            or ("Prueba confirmada por ntfy." if job.id is None else "Aviso confirmado por ntfy.")
        )
        self.window.statusBar().showMessage(self.status.text(), 5000)
        self.refresh()
        job.deleteLater()
        self.sender = None
        self.queue_timer.start(500)
