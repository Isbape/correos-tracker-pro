"""Sesión pública en memoria. Nunca guarda cookies ni credenciales en el histórico."""

import re
from urllib.parse import urlsplit

import requests

from core.parser import parse

LOCATOR = "https://www.correos.es/es/es/herramientas/localizador/envios"


def public_url(url):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or not (u.hostname or "").endswith(".correos.es")
        or u.port not in (None, 443)
        or u.username
        or u.password
        or u.query
        or u.fragment
    ):
        raise ValueError("Configura una URL HTTPS pública de Correos sin parámetros.")
    return url


class Client:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Referer": LOCATOR,
                "Origin": "https://www.correos.es",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CorreosTrackerPro/1.0",
            }
        )

    def query(self, code, config):
        if not re.fullmatch("[a-zA-Z0-9-]{4,64}", code):
            raise ValueError("Revisa el código de seguimiento.")
        if code.upper() in {"PKDEMO000000001X", "PKDEMO0000000010149348X"}:
            raise ValueError(
                "El envío de demostración es ficticio. Introduce un código real para consultar Correos."
            )
        url = public_url(config["url"])
        headers = dict(config.get("headers", {}))

        def get():
            return self.session.get(
                url,
                params={"text": code, "language": "ES"},
                headers=headers,
                timeout=(5, 12),
                allow_redirects=False,
            )

        try:
            response = get()
            if response.status_code == 401 and config.get("refresh_url"):
                method = config.get("refresh_method", "POST")
                if method not in ("GET", "POST"):
                    raise ValueError("Método de renovación incorrecto.")
                refresh = self.session.request(
                    method, public_url(config["refresh_url"]), timeout=(5, 10), allow_redirects=False
                )
                if refresh.status_code == 200:
                    token_field = config.get("token_field", "access_token")
                    if token_field:
                        value = refresh.json()
                        for key in token_field.split("."):
                            value = value.get(key, {}) if isinstance(value, dict) else None
                        if isinstance(value, str) and value:
                            headers["Authorization"] = "Bearer " + value
                    response = get()
            if response.status_code == 204:
                raise ValueError(
                    "Correos no tiene resultados para este código. Comprueba el número de envío."
                )
            if response.status_code == 429:
                raise ValueError(
                    "Correos ha limitado temporalmente las consultas. Vuelve a intentarlo más tarde."
                )
            if response.status_code != 200:
                raise ValueError(
                    f"Correos respondió HTTP {response.status_code}. Puede requerir sesión o autorización."
                )
            if response.content.lstrip().startswith(b"<"):
                raise ValueError("Correos devolvió una página web. Puede requerir validación manual.")
            data = response.json()
            if isinstance(data, dict) and "shipment" not in data:
                info = data.get("moreInformation")
                desc = info.get("description") if isinstance(info, dict) else None
                raise ValueError(
                    str(desc or data.get("message") or "El servidor no devolvió datos de seguimiento.")
                )
            parse(data)
            return data
        except requests.exceptions.JSONDecodeError as exc:
            raise ValueError(
                "La respuesta de Correos no contiene JSON válido. Inténtalo más tarde."
            ) from exc
        except requests.exceptions.SSLError as exc:
            raise ValueError("No se pudo verificar el certificado HTTPS de Correos.") from exc
        except requests.exceptions.Timeout as exc:
            raise ValueError("Se agotó el tiempo de espera al consultar Correos.") from exc
        except requests.exceptions.ConnectionError as exc:
            if "FileNotFoundError" in str(exc):
                raise ValueError(
                    "Falta un archivo necesario para iniciar HTTPS. Revisa la instalación."
                ) from exc
            raise ValueError(
                "No se pudo establecer la conexión con Correos. Comprueba la red."
            ) from exc
        except requests.RequestException as exc:
            raise ValueError("La petición a Correos no pudo completarse.") from exc
