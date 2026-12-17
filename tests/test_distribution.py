"""Comprueba que los datos privados se mantengan fuera de la distribución."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.api_client import Client
from core.centers_db import ROOT, Catalog, user_catalogs


class DistributionTests(unittest.TestCase):
    def test_isolated_settings(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            user = user_catalogs(base)
            self.assertEqual(user, base / "data")
            self.assertEqual(Catalog(user).data, Catalog().data)
            local = user / "connection.json"
            original = json.loads(local.read_text(encoding="utf-8"))
            self.assertEqual(set(original["headers"]), {"Accept", "Accept-Language"})
            self.assertFalse(original["refresh_url"])
            local.write_text('{"holidays":["2027-01-01"]}', encoding="utf-8")
            self.assertEqual(user_catalogs(base), user)
            self.assertEqual(json.loads(local.read_text(encoding="utf-8"))["holidays"], ["2027-01-01"])

    def test_demo_cannot_be_queried(self):
        doc = json.loads((ROOT / "examples/zaragoza.json").read_text(encoding="utf-8"))
        p = doc["shipment"][0]
        client = Client()
        self.addCleanup(client.session.close)
        with patch.object(client.session, "get") as get:
            for field in ("shipmentCode", "expeditionCode"):
                self.assertTrue(p[field].startswith("PKDEMO"))
                with self.assertRaisesRegex(ValueError, "ficticio"):
                    client.query(p[field], {})
            get.assert_not_called()
