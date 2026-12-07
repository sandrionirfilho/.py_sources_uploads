"""Histórico e o texto de confirmação da atualização."""
from __future__ import annotations

from app.version import APP_NAME, VERSION_HISTORY, __version__


def _sem_v(texto: str) -> str:
    return texto.removeprefix("v")


def historico() -> list[dict]:
    atual = _sem_v(__version__)
    return [
        {
            "versao": _sem_v(item.version),
            "data": item.date,
            "texto": item.description,
            "atual": _sem_v(item.version) == atual,
        }
        for item in VERSION_HISTORY
    ]


def confirmacao(versao: str, silenciosa: bool) -> str:
    extra = (
        f"O instalador vai rodar em silêncio e o {APP_NAME} será fechado."
        if silenciosa
        else "O assistente do instalador será exibido."
    )
    return f"Há uma nova versão v{versao}.\nDeseja atualizar?\n\n{extra}"
