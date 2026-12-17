"""Mensajes de diagnóstico para fallos de red, sin consultas externas."""

import unittest
from unittest.mock import Mock

import requests
from urllib3.exceptions import ProtocolError

from core.api_client import Client


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        self.client = Client()
        self.addCleanup(self.client.session.close)
        self.config = {"url": "https://api1.correos.es/envios"}
        self.client.session.get = Mock()

    def test_tls_and_network_errors(self):
        # urllib3 envuelve el fallo del contexto SSL antes de pasarlo a requests.
        cause = ProtocolError("Connection aborted.", FileNotFoundError(2, "No such file or directory"))
        for error, detail in (
            (requests.ConnectionError(cause), "archivo"),
            (requests.exceptions.SSLError("TLS"), "certificado"),
            (requests.Timeout(), "tiempo de espera"),
            (requests.ConnectionError("offline"), "red"),
        ):
            with self.subTest(detail=detail):
                self.client.session.get.side_effect = error
                with self.assertRaisesRegex(ValueError, detail):
                    self.client.query("TEST", self.config)

    def test_bad_json(self):
        response = requests.Response()
        response.status_code = 200
        response._content = b"{"
        self.client.session.get.return_value = response
        with self.assertRaisesRegex(ValueError, "JSON"):
            self.client.query("TEST", self.config)

    def test_empty_and_throttled(self):
        for status, detail in ((204, "resultados"), (429, "limitado")):
            with self.subTest(status=status):
                self.client.session.get.return_value = Mock(status_code=status)
                with self.assertRaisesRegex(ValueError, detail):
                    self.client.query("TEST", self.config)
