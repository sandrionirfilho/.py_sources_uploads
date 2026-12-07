from __future__ import annotations

import json
import socket
from pathlib import Path

from app.catalogo import Instalador, mais_recente
from app.config import Fonte, numero_comando
from app.constantes import TAMANHO_BLOCO


def pasta_do_produto(fontes: list[Fonte], produto: str) -> Path | None:
    for fonte in fontes:
        if fonte.produto == produto:
            return Path(fonte.pasta)
    return None


def atender(conexao: socket.socket, fontes: list[Fonte]) -> str:
    pedido = _ler_pedido(conexao)
    operacao = pedido.get("op")
    produto = str(pedido.get("produto", "")).strip()
    pasta = pasta_do_produto(fontes, produto)
    instalador = mais_recente(pasta) if pasta is not None else None
    if operacao == "consulta":
        _enviar(conexao, _resumo(produto, instalador))
        return f"consulta {produto or 'sem produto'}"
    if operacao == "comando":
        numero = numero_comando(fontes, produto)
        _enviar(conexao, {"op": "comando", "produto": produto, "numero": numero})
        return f"comando {produto or 'sem produto'} {numero}"
    if operacao == "baixar":
        if instalador is None:
            _enviar(conexao, {"op": "ausente", "produto": produto})
            return f"sem instalador de {produto}"
        _enviar(conexao, _resumo(produto, instalador))
        _enviar_arquivo(conexao, instalador)
        return f"enviado {instalador.caminho.name}"
    _enviar(conexao, {"op": "falha", "motivo": "pedido desconhecido"})
    return "pedido desconhecido"


def _resumo(produto: str, instalador: Instalador | None) -> dict:
    if instalador is None:
        return {"op": "ausente", "produto": produto}
    return {
        "op": "versao",
        "produto": produto,
        "versao": instalador.versao,
        "arquivo": instalador.caminho.name,
        "tamanho": instalador.tamanho,
    }


def _enviar(conexao: socket.socket, mensagem: dict) -> None:
    conexao.sendall((json.dumps(mensagem, ensure_ascii=False) + "\n").encode("utf-8"))


def _enviar_arquivo(conexao: socket.socket, instalador: Instalador) -> None:
    restante = instalador.tamanho
    with instalador.caminho.open("rb") as arquivo:
        while restante:
            bloco = arquivo.read(min(TAMANHO_BLOCO, restante))
            if not bloco:
                break
            conexao.sendall(bloco)
            restante -= len(bloco)


def _ler_pedido(conexao: socket.socket) -> dict:
    dados = b""
    while b"\n" not in dados:
        pedaco = conexao.recv(4096)
        if not pedaco:
            raise ConnectionError("conexao encerrada")
        dados += pedaco
        if len(dados) > 65536:
            raise ConnectionError("pedido grande")
    return json.loads(dados.split(b"\n", 1)[0].decode("utf-8"))
