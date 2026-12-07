"""Envia o comando de atualização para um BKP Transfer na porta 51551."""

from __future__ import annotations

import json
import socket


def enviar_atualizacao(host: str, porta: int, produto: str, timeout: float = 8) -> str:
    with socket.create_connection((host, porta), timeout) as conexao:
        conexao.settimeout(timeout)
        pedido = json.dumps({"op": "atualizar", "produto": produto}, ensure_ascii=False) + "\n"
        conexao.sendall(pedido.encode("utf-8"))
        dados = b""
        while b"\n" not in dados:
            pedaco = conexao.recv(4096)
            if not pedaco:
                raise OSError("conexao encerrada")
            dados += pedaco
            if len(dados) > 65536:
                raise OSError("resposta grande")
    resposta = json.loads(dados.split(b"\n", 1)[0].decode("utf-8"))
    operacao = str(resposta.get("op", ""))
    if operacao in ("aceito", "ocupado", "recusado"):
        return operacao
    raise OSError(str(resposta.get("motivo") or "resposta recusada"))
