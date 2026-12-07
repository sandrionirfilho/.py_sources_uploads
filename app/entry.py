"""Entrada do executável.

O serviço do Windows precisa seguir sem carregar a interface.
"""
from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    if "--servico" in args:
        from app.servico_windows import main as servico

        servico()
        return 0
    from app.ui.desktop import main as janela

    return janela(oculto="--oculto" in args)
