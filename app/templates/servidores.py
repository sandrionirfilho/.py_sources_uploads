"""Servidores que recebem o comando. A grade fica na página."""
from __future__ import annotations

from app.config import Servidor, exportar_servidores, importar_servidores, mesclar_servidor, produtos_marcados


def linhas(servidores: list[Servidor]) -> list[dict]:
    return [
        {
            "id": str(indice),
            "nome": item.nome,
            "endereco": item.endereco,
            "produtos": list(item.produtos),
            "softwares": ", ".join(item.produtos),
        }
        for indice, item in enumerate(servidores)
    ]


def adicionar(servidores: list[Servidor], nome: str, endereco: str, produtos: list[str] | None = None) -> list[Servidor]:
    return mesclar_servidor(servidores, None, nome, endereco, produtos or [])


def salvar(
    servidores: list[Servidor],
    indice: int,
    nome: str,
    endereco: str,
    produtos: list[str] | None = None,
) -> list[Servidor]:
    if not 0 <= indice < len(servidores):
        raise ValueError("Selecione um servidor na lista.")
    return mesclar_servidor(servidores, indice, nome, endereco, produtos)


def aplicar_marca(servidores: list[Servidor], indices: list[int], produto: str, marcado: bool) -> list[Servidor]:
    produto = produto.strip()
    if not produto:
        raise ValueError("Informe o software.")
    escolhidos = {int(indice) for indice in indices}
    proposta = [Servidor(item.nome, item.endereco, list(item.produtos)) for item in servidores]
    for indice in escolhidos:
        if not 0 <= indice < len(proposta):
            continue
        item = proposta[indice]
        nomes = [nome for nome in item.produtos if nome.casefold() != produto.casefold()]
        if marcado:
            nomes.append(produto)
        item.produtos = sorted(produtos_marcados(nomes), key=str.casefold)
    return proposta


def remover(servidores: list[Servidor], indice: int) -> list[Servidor]:
    if not 0 <= indice < len(servidores):
        raise ValueError("Selecione um servidor na lista.")
    return [item for i, item in enumerate(servidores) if i != indice]


def exportar(servidores: list[Servidor]) -> str:
    if not servidores:
        raise ValueError("Não há servidores para exportar.")
    return exportar_servidores(servidores)


def importar(servidores: list[Servidor], texto: str) -> list[Servidor]:
    return importar_servidores(servidores, texto)
