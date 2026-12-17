"""Prueba de integración de la ventana y de Leaflet. Ejecutar con -m tests.smoke_gui."""

import json
import shutil
import ssl
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import requests
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.centers_db import ROOT, Catalog
from main import Window


def wait_for(predicate):
    for _ in range(150):
        if predicate():
            return
        QTest.qWait(100)
    raise AssertionError("El componente no respondió durante la prueba.")


def run():
    # Comprobar el empaquetado TLS sin establecer conexiones externas.
    context = ssl.create_default_context(cafile=requests.certs.where())
    assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
    assert context.cert_store_stats()["x509_ca"] > 0
    app = QApplication([])
    app.setStyle("Fusion")
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d) / "data"
        shutil.copytree(ROOT / "data", folder)
        with patch("main.Catalog", return_value=Catalog(folder)):
            w = Window(":memory:")
        w.offline_test = True
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        w.go(1)
        wait_for(lambda: w.network.ready)
        state = []
        w.network.web.page().runJavaScript(
            "JSON.stringify([points.length,Object.keys(layers).length,provinces.features.length])",
            0,
            state.append,
        )
        wait_for(lambda: state)
        assert json.loads(state[0]) == [6, 8, 52], state
        w.toggle()
        w.go(3)
        w.editor.group.setCurrentIndex(2)
        w.editor.inputs["name"].setText("Prueba local")
        w.editor.save()
        assert Catalog(folder).data["products"]["PK"]["name"] == "Prueba local"
        doc = json.loads((ROOT / "examples/zaragoza.json").read_text(encoding="utf-8"))
        w.ingest(doc)
        doc["shipment"][0]["customs"]["callCustoms"] = True
        w.client.query = Mock(return_value=doc)
        w.query()
        wait_for(lambda: w.fetch.isEnabled())
        assert w.version.count() == 2 and len(w.history.codes()) == 1
        assert w.client.query.call_args.args[0] == doc["shipment"][0]["expeditionCode"]
        w.go(2)
        w.inspector.show_diff.setChecked(True)
        assert "callCustoms" in w.inspector.edit.toPlainText()
        w.version.setCurrentIndex(1)
        assert w.item["raw"]["customs"]["callCustoms"] is False
        w.go(5)
        panel = w.notifications
        panel.enabled.setChecked(True)
        panel.topic.setText("test-local")
        panel.auto.setChecked(True)
        panel.save()
        assert w.auto_timer.isActive()
        doc["shipment"][0]["events"][-1]["phase"] = "3"
        with (
            patch("core.api_client.Client.query", return_value=doc) as fetch,
            patch("ui.notifications.publish") as post,
        ):
            w.poll()
            wait_for(lambda: not w.polling and not panel.working)
            assert fetch.call_count == 1 and post.call_count == 1
            assert w.history.alerts.counts() == {"sent": 1}
            w.poll()
            wait_for(lambda: not w.polling and not panel.working)
            assert post.call_count == 1
            w.go(4)
            assert "Guardados  ·  1" in w.shipments.summary.text()
        w.shipments.open(doc["shipment"][0]["shipmentCode"])
        assert w.pages.currentIndex() == 0 and w.search.currentText() == w.item["code"]
        with patch("sys.excepthook") as unexpected:
            w.close()
            assert not panel.queue_timer.isActive()
            QTest.qWait(650)
            unexpected.assert_not_called()
        print("OK · ventana, mapa, catálogo temporal, actualización simulada, histórico y diff")


if __name__ == "__main__":
    run()
