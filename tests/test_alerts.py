"""Pruebas de avisos sin utilizar ningún servidor externo."""

import json
import threading
import unittest
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import Mock, patch

from core.alerts import Alerts, Settings, publish
from core.centers_db import ROOT
from core.history import History


class AlertTests(unittest.TestCase):
    def setUp(self):
        self.h = History(":memory:")
        self.addCleanup(self.h.db.close)
        self.a = self.h.alerts
        self.doc = json.loads((ROOT / "examples/zaragoza.json").read_text(encoding="utf-8"))
        self.opts = Settings(topic="test-local", enabled=True, token="test-token")
        self.a.save(self.opts)

    def test_windows_protection(self):
        encrypted = self.h.db.execute("SELECT encrypted FROM preferences").fetchone()[0]
        self.assertNotIn(b"test-token", encrypted)
        self.assertEqual(Alerts(self.h.db).prefs, self.opts)

    def test_new_same_changed(self):
        self.h.save(self.doc)
        i, title, msg = self.a.pending()
        self.assertIn("Nuevo", title)
        self.assertNotIn(self.doc["shipment"][0]["shipmentCode"], msg)
        self.a.complete(i, True)
        self.h.save(self.doc)
        self.assertIsNone(self.a.pending())
        self.doc["shipment"][0]["events"].reverse()
        self.h.save(self.doc)
        self.assertIsNone(self.a.pending())
        self.doc["shipment"][0]["date_delivery_sum"] = "jueves"
        self.h.save(self.doc)
        self.assertIn("Fecha de entrega", self.a.pending()[2])
        self.assertEqual(self.a.counts(), {"sent": 1, "pending": 1})

    def test_multiple_and_disabled(self):
        self.a.save(Settings())
        self.h.save(self.doc)
        self.a.save(self.opts)
        self.doc["shipment"].append({"shipmentCode": "RF", "events": []})
        self.h.save(self.doc)
        self.assertEqual(self.a.counts(), {"pending": 1})
        self.a.save(Settings())
        self.assertIsNone(self.a.pending())

    def test_retry_and_isolation(self):
        self.h.save(self.doc)
        i, _, _ = self.a.pending()
        self.a.complete(i, False)
        self.assertIsNone(self.a.pending())
        self.a.retry()
        self.assertEqual(self.a.pending()[0], i)
        self.a.save(replace(self.opts, topic="other-local"))
        self.assertIsNone(self.a.pending())

    def test_limits(self):
        for opt in [
            replace(self.opts, server="http://example.org"),
            replace(self.opts, topic="a/b"),
            replace(self.opts, server="https://foo:secret@example.org"),
        ]:
            with self.assertRaises(ValueError):
                opt.validate()
        with patch("core.alerts.requests.post", return_value=Mock(status_code=401)):
            with self.assertRaisesRegex(ValueError, "401"):
                publish(self.opts, "Prueba", "test")

    def test_loopback_ntfy(self):
        seen = []

        class Ntfy(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return

            def do_POST(self):
                data = self.rfile.read(int(self.headers["Content-Length"])).decode()
                seen.append((self.path, self.headers.get("Authorization"), data))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"id":"ok","topic":"test-local"}')

        with HTTPServer(("127.0.0.1", 0), Ntfy) as local:
            local.timeout = 5
            th = threading.Thread(target=local.handle_request, daemon=True)
            th.start()
            prefs = replace(self.opts, server=f"http://127.0.0.1:{local.server_port}")
            publish(prefs, "Prueba", "Seguimiento local · España")
            th.join(5)
            self.assertEqual(seen, [("/test-local", "Bearer test-token", "Seguimiento local · España")])
