"""Escolhe o instalador de versão maior publicado numa pasta."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.version import chave_versao, versao_numerica_windows

_INSTALADOR = re.compile(r"-v(.+)-Setup\.exe$", re.IGNORECASE)


@dataclass(frozen=True)
class Instalador:
    versao: str
    caminho: Path
    tamanho: int


def versao_do_nome(nome: str) -> str | None:
    encontrado = _INSTALADOR.search(nome)
    if not encontrado:
        return None
    texto = encontrado.group(1).strip()
    if not texto or texto.startswith(".") or ".." in texto or "/" in texto or "\\" in texto:
        return None
    try:
        versao_numerica_windows(texto)
    except ValueError:
        return None
    return texto


def mais_recente(pasta: Path) -> Instalador | None:
    if not pasta.is_dir():
        return None
    escolhido: Instalador | None = None
    chave_escolhida: tuple[int, int, int, str, int] | None = None
    for caminho in pasta.iterdir():
        if not caminho.is_file():
            continue
        versao = versao_do_nome(caminho.name)
        if versao is None:
            continue
        chave = chave_versao(versao)
        if chave_escolhida is None or chave > chave_escolhida:
            chave_escolhida = chave
            escolhido = Instalador(versao, caminho, caminho.stat().st_size)
    return escolhido


def listar(pasta: Path) -> list[Instalador]:
    if not pasta.is_dir():
        return []
    itens = []
    for caminho in pasta.iterdir():
        if not caminho.is_file():
            continue
        versao = versao_do_nome(caminho.name)
        if versao is None:
            continue
        itens.append(Instalador(versao, caminho, caminho.stat().st_size))
    itens.sort(key=lambda item: chave_versao(item.versao), reverse=True)
    return itens
