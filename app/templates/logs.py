"""Leitura do log para a tela. O arquivo continua uploads.log."""
from __future__ import annotations

from pathlib import Path


def texto_memoria(linhas: list[str]) -> str:
    return "\n".join(linhas[-400:])


def texto_arquivo(caminho: Path) -> str:
    if not caminho.is_file():
        return ""
    try:
        tamanho = caminho.stat().st_size
        with caminho.open("rb") as arquivo:
            arquivo.seek(max(0, tamanho - 12000))
            bruto = arquivo.read()
        if tamanho > 12000:
            quebra = bruto.find(b"\n")
            if quebra >= 0:
                bruto = bruto[quebra + 1 :]
        linhas = [linha for linha in bruto.decode("utf-8", errors="replace").splitlines() if linha]
    except OSError:
        return ""
    return "\n".join(linhas[-400:])
