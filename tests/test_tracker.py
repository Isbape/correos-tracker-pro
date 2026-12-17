import json
import shutil
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

from core.api_client import Client, public_url
from core.centers_db import LAYERS, ROOT, Catalog
from core.eta_estimator import estimate
from core.history import History
from core.parser import SYNC, decode, diff, parse
from core.routing_engine import path, route

NIGHT = datetime(2025, 4, 3, 1)
DAY = datetime(2025, 4, 3, 9)


class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.cat = Catalog()
        self.doc = json.loads((ROOT / "examples/zaragoza.json").read_text(encoding="utf-8"))
        self.p = parse(self.doc)[0]

    def append(self, mask, hour="08:45:00", phase="2"):
        self.doc["shipment"][0]["events"].append(
            dict(
                eventDate="03/04/2025",
                eventTime=hour,
                codired=mask,
                phase=phase,
                summaryText="En tránsito",
            )
        )
        self.p = parse(self.doc)[0]

    def test_contract(self):
        self.assertEqual(self.p["code"], "PKDEMO0000000010149348X")
        self.assertEqual(
            list(self.p["fields"].values()), ["PK", "DEMO00", "0000001", "01", "49348", "X"]
        )
        self.assertEqual(len(self.p["raw"]["expeditionCode"]), 16)
        self.doc["shipment"][0]["events"].reverse()
        p = parse(self.doc)[0]
        self.assertEqual(p["notes"], [SYNC])
        self.assertEqual([e["eventTime"] for e in p["events"]], ["11:05:00", "19:10:00", "19:12:00"])
        self.assertTrue(p["events"][-1]["sync"])

    def test_exact_and_masked(self):
        self.assertEqual(set(self.cat.data["codired_overrides"]), {"5026894", "5004996"})
        r = self.cat.resolve("5026894")
        self.assertEqual((r["name"], r["level"]), ("CTA Zaragoza (PLAZA)", "VERIFICADO"))
        self.assertIn("Admisión", self.cat.resolve("5004996")["type"])
        for mask, name in [("28xxxxx", "Madrid"), ("47xxxxx", "Valladolid"), ("49xxxxx", "Zamora")]:
            r = self.cat.resolve(mask)
            self.assertEqual(r["level"], "INFERIDO POR PROVINCIA")
            self.assertIn(name, r["name"])
        for invalid in ("99xxxxx", None, "28", "28!bad!"):
            self.assertEqual(self.cat.resolve(invalid)["level"], "DESCONOCIDO")

    def test_coverage(self):
        hubs = [c for c in self.cat.centers.values() if c["type"] == "CTA"]
        self.assertEqual(len(hubs), 18)
        self.assertEqual(len(set(c["area"] for c in hubs)), 7)
        self.assertEqual(
            sorted(p for c in hubs for p in c["prefixes"] if len(p) == 2),
            [f"{i:02}" for i in range(1, 53)],
        )
        for k in range(1, 53):
            self.assertIsNotNone(path(self.cat.data["routes"], "28", f"{k:02}", "PQ"))
        self.assertEqual(set(e["layer"] for e in self.cat.data["routes"]), set(LAYERS))

    def test_bcn(self):
        self.assertEqual(self.cat.hub("08001"), "colon")
        self.assertEqual(self.cat.destination("08099"), "colon")
        self.assertEqual(self.cat.destination("08172"), "08")
        self.assertEqual(self.cat.hub("08"), "08")

    def test_rural(self):
        plan = route(self.p, self.cat, NIGHT)
        self.assertEqual(plan["nodes"], ["50", "28", "47", "49", "puebla", "49348"])
        self.assertEqual([r["corridor"] for r in plan["legs"][:2]], ["A-2", "A-6"])
        self.assertEqual(
            [r["state"] for r in plan["legs"]], ["en tránsito estimado"] + ["proyectado"] * 4
        )
        self.assertTrue(all(r["state"] == "proyectado" for r in route(self.p, self.cat, DAY)["legs"]))

    def test_anchors(self):
        self.append("28xxxxx", "00:40:00")
        self.assertEqual(route(self.p, self.cat, NIGHT)["legs"][0]["state"], "confirmado")
        self.append("49xxxxx")
        p = route(self.p, self.cat, DAY)
        self.assertEqual(p["observed"], ["50", "28", "49"])
        self.assertEqual(p["legs"][1]["state"], "intermedio inferido")
        self.assertEqual(p["legs"][3]["state"], "en tránsito estimado")

    def test_customs(self):
        self.p["raw"]["customs"]["callCustoms"] = True
        self.assertIn("oci", route(self.p, self.cat, NIGHT)["nodes"])
        self.assertEqual(route(self.p, self.cat, NIGHT, mode="export")["nodes"][-1], "cti")
        self.assertEqual(estimate(self.p, self.cat, NIGHT)[0], "Sin estimación")

    def test_eta(self):
        pk = estimate(self.p, self.cat, NIGHT)
        self.assertIn("24–48", pk[0])
        self.assertIn("03/04/2025 19:12", pk[1])
        self.assertIn("08:30", " ".join(pk[2]))
        self.p["fields"]["Producto"] = "PQ"
        pq = estimate(self.p, self.cat, NIGHT)
        self.assertIn("48–72", pq[0])
        self.assertNotEqual(pk[1], pq[1])
        self.assertIn("fin de semana", " ".join(pq[2]))
        self.assertIn("06/04", estimate(self.p, self.cat, NIGHT, campaign=True)[1])
        self.p["raw"]["date_delivery_sum"] = "Ventana oficial"
        self.assertEqual(estimate(self.p, self.cat, NIGHT, campaign=True)[1], "Ventana oficial")

    def test_morning(self):
        self.append("47xxxxx")
        self.assertIn("segundo día", " ".join(estimate(self.p, self.cat, DAY)[2]))
        self.append("49xxxxx", "08:55:00")
        self.assertIn("temprana", " ".join(estimate(self.p, self.cat, DAY)[2]))

    def test_no_fake_final_mile(self):
        p = route(self.p, self.cat, NIGHT, cp="49001")
        self.assertEqual(p["nodes"][-1], "49")
        self.assertIn("sin ruta local", " ".join(p["notes"]))

    def test_multiple_and_empty(self):
        self.assertEqual(parse({"shipment": []}), [])
        self.doc["shipment"].append({"shipmentCode": "RF", "events": None})
        self.assertEqual(len(parse(self.doc)), 2)
        self.assertNotIn("CP", decode("RF"))
        self.assertFalse(route(parse(self.doc)[1], self.cat)["legs"])
        for bad in (
            {},
            None,
            {"shipment": [None]},
            {"shipment": [{"shipmentCode": "PK", "events": {}}]},
        ):
            with self.assertRaises(ValueError):
                parse(bad)

    def test_history(self):
        h = History(":memory:")
        self.addCleanup(h.db.close)
        h.save(self.doc)
        self.append("49xxxxx", phase="3")
        self.p["raw"].update(date_delivery_sum="mañana", modify={}, customs={})
        h.save(self.doc)
        doc, p, prev, changes = h.view(self.p["code"])
        self.assertEqual(doc, self.doc)
        self.assertEqual(len(prev["shipment"][0]["events"]), 3)
        self.assertEqual(len(changes), 6)
        self.assertEqual(diff(p, p), [])
        self.assertEqual(h.view(self.p["code"], 1)[3], ["Primera consulta"])

    def test_catalog_transaction(self):
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d) / "data"
            shutil.copytree(ROOT / "data", directory)
            c = Catalog(directory)
            c.save("codired_overrides", {})
            self.assertIn("INFERIDO", Catalog(directory).resolve("5026894")["level"])
            with self.assertRaises(ValueError):
                c.save("centers", {})
            self.assertIn("28", Catalog(directory).centers)

    def test_public_client(self):
        client = Client()
        self.addCleanup(client.session.close)
        config = {
            "url": "https://api1.correos.es/envios",
            "refresh_url": "https://www.correos.es/RefreshToken",
        }
        good = Mock(status_code=200, content=b"{}")
        good.json.return_value = self.doc
        client.session.get = Mock(side_effect=[Mock(status_code=401), good])
        refresh = Mock(status_code=200)
        refresh.json.return_value = {"access_token": "test"}
        client.session.request = Mock(return_value=refresh)
        self.assertEqual(client.query("TEST", config), self.doc)
        self.assertEqual(client.session.get.call_args.kwargs["headers"]["Authorization"], "Bearer test")
        client.session.get = Mock(return_value=Mock(status_code=200, content=b"<html>"))
        with self.assertRaises(ValueError):
            client.query("TEST", config)
        with self.assertRaises(ValueError):
            public_url("http://example.org/")


if __name__ == "__main__":
    unittest.main()
