from __future__ import annotations

import ctypes
import sys
from pathlib import Path


def pasta_projeto() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def pasta_estatica() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS")) / "app" / "static"
    return Path(__file__).resolve().parent / "static"


def caminho_icone() -> Path:
    return pasta_estatica() / "logo.ico"


def caminho_logo() -> Path:
    return pasta_estatica() / "logo.png"


def preparar_windows() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "BomFuturo.Automacao.SourcesUploads"
        )
    except OSError:
        return
