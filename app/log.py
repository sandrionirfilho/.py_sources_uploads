"""Log em arquivo, compartilhado pelo serviço e pela janela."""

from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path

_trava = threading.Lock()
_LIMITE = 1_000_000


def registrar(pasta: Path, nivel: str, mensagem: str) -> str:
    pasta.mkdir(parents=True, exist_ok=True)
    data = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    linha = f"[{data}] [{nivel}] app - {mensagem}"
    destino = pasta / "uploads.log"
    with _trava:
        if destino.is_file() and destino.stat().st_size > _LIMITE:
            antigo = pasta / "uploads.log.1"
            antigo.unlink(missing_ok=True)
            destino.replace(antigo)
        with destino.open("a", encoding="utf-8") as arquivo:
            arquivo.write(linha + "\n")
    return linha
