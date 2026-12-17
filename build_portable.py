"""Crea un único EXE de Windows desde las fuentes y los recursos públicos."""

import ssl
import struct
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QSize
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build" / "portable"
NAME = "CorreosTrackerPro-Portable"


def icon_file():
    renderer = QSvgRenderer(str(ROOT / "ui/icon.svg"))
    if not renderer.isValid():
        raise ValueError("No se pudo leer el icono.")
    sizes = [16, 24, 32, 48, 64, 128, 256]
    directory = bytearray(struct.pack("<HHH", 0, 1, len(sizes)))
    images = bytearray()
    for size in sizes:
        image = QImage(QSize(size, size), QImage.Format_ARGB32)
        image.fill(0)
        painter = QPainter(image)
        renderer.render(painter)
        painter.end()
        buffer = QBuffer()
        buffer.open(QIODevice.WriteOnly)
        if not image.save(buffer, "PNG"):
            raise RuntimeError("No se pudo generar el icono.")
        data = bytes(buffer.data())
        offset = 6 + 16 * len(sizes) + len(images)
        directory.extend(
            struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        )
        images.extend(data)
    path = BUILD / "tracker.ico"
    path.write_bytes(directory + images)
    return path


def build():
    if sys.platform != "win32" or sys.maxsize < 2**32:
        raise SystemExit("Compila en Windows con Python de 64 bits.")
    BUILD.mkdir(parents=True, exist_ok=True)
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onefile",
        "--windowed",
        "--noupx",
        "--noconfirm",
        "--specpath",
        str(BUILD),
        "--workpath",
        str(BUILD / "work"),
        "--distpath",
        str(ROOT / "dist"),
        "--name",
        NAME,
        "--icon",
        str(icon_file()),
        "--version-file",
        str(ROOT / "windows-version.txt"),
        "--collect-data",
        "tzdata",
        "--hidden-import",
        "PySide6.QtSvg",
    ]
    assets = [
        "data/centers.json",
        "data/codired_overrides.json",
        "data/products.json",
        "data/routes.json",
        "data/connection.example.json",
        "examples/zaragoza.json",
        "ui/map/index.html",
        "ui/map/leaflet.js",
        "ui/map/leaflet.css",
        "ui/map/LICENSE-Leaflet.txt",
        "ui/map/map.js",
        "ui/map/spain.js",
        "ui/map/images/layers.png",
        "ui/map/images/layers-2x.png",
        "ui/check.svg",
        "ui/down.svg",
        "ui/icon.svg",
        "THIRD_PARTY.md",
    ]
    assets.extend(f"ui/icons/{k}.svg" for k in ("bell", "catalog", "diff", "home", "map", "ship"))
    for path in assets:
        args.extend(["--add-data", f"{ROOT / path}:{Path(path).parent}"])
    # Algunas distribuciones de Python cargan este recurso junto a ssl.py
    # al crear cualquier contexto TLS, antes de leer el almacén de certifi.
    policy = Path(ssl.__file__).with_name("codex-rejected-cas.pem")
    if policy.is_file():
        args.extend(["--add-data", f"{policy}:."])
    subprocess.run([*args, str(ROOT / "portable.py")], check=True, cwd=ROOT)
    subprocess.run([str(ROOT / "dist" / f"{NAME}.exe"), "--self-test"], check=True, timeout=120)


if __name__ == "__main__":
    build()
