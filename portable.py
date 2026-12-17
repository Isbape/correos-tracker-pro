"""Arranque de la edición portátil de Windows."""

import sys
from pathlib import Path

from main import main


def portable_main():
    if sys.argv[1:] == ["--self-test"]:
        from tests.smoke_gui import run

        run()
        return 0
    program = Path(sys.executable if getattr(sys, "frozen", False) else __file__)
    return main(portable_home=program.resolve().parent / "CorreosTrackerPro-Datos")


if __name__ == "__main__":
    sys.exit(portable_main())
