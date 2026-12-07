"""Caminhos publicados. A grade fica na página."""
from __future__ import annotations

from pathlib import Path

from app.catalogo import listar, mais_recente
from app.config import Configuracao, Fonte


def linhas(configuracao: Configuracao) -> list[dict]:
    return [
        {"id": str(indice), "produto": fonte.produto, "pasta": fonte.pasta}
        for indice, fonte in enumerate(configuracao.fontes)
    ]


def arquivos(fonte: Fonte) -> list[dict]:
    pasta = Path(fonte.pasta)
    if not pasta.is_dir():
        return [{"id": "0", "marca": "", "versao": "", "arquivo": "pasta ainda não existe", "tamanho": "", "aviso": True}]
    atual = mais_recente(pasta)
    itens = listar(pasta)
    if not itens:
        return [{"id": "0", "marca": "", "versao": "", "arquivo": "nenhum instalador", "tamanho": "", "aviso": False}]
    linhas_arquivo = []
    for indice, item in enumerate(itens):
        marca = atual is not None and item.caminho == atual.caminho
        linhas_arquivo.append(
            {
                "id": str(indice),
                "marca": "atual" if marca else "",
                "versao": f"v{item.versao}",
                "arquivo": item.caminho.name,
                "tamanho": f"{item.tamanho} bytes",
                "aviso": False,
            }
        )
    return linhas_arquivo


def adicionar(configuracao: Configuracao, produto: str, pasta: str) -> None:
    produto = produto.strip()
    pasta = pasta.strip()
    if not produto or not pasta:
        raise ValueError("Informe o produto e a pasta.")
    if any(item.produto.casefold() == produto.casefold() for item in configuracao.fontes):
        raise ValueError(f"O produto {produto} já existe.")
    configuracao.fontes.append(Fonte(produto, pasta))


def salvar(configuracao: Configuracao, indice: int, produto: str, pasta: str) -> None:
    produto = produto.strip()
    pasta = pasta.strip()
    if not 0 <= indice < len(configuracao.fontes):
        raise ValueError("Selecione um caminho na lista.")
    if not produto or not pasta:
        raise ValueError("Informe o produto e a pasta.")
    if any(item.produto.casefold() == produto.casefold() for i, item in enumerate(configuracao.fontes) if i != indice):
        raise ValueError(f"O produto {produto} já existe.")
    configuracao.fontes[indice] = Fonte(produto, pasta)


def remover(configuracao: Configuracao, indice: int) -> None:
    if not 0 <= indice < len(configuracao.fontes):
        raise ValueError("Selecione um caminho na lista.")
    if len(configuracao.fontes) <= 1:
        raise ValueError("Mantenha ao menos um caminho.")
    del configuracao.fontes[indice]
