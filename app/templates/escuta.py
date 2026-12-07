"""Textos da escuta e o disparo do comando. A tela fica na página."""
from __future__ import annotations

import threading

from app.constantes import PORTA, PORTA_COMANDO, SERVIDOR_ORIGEM
from app.envio import enviar_atualizacao


def texto(ligada: bool, servico_ativo: bool, nome: str, ip: str) -> str:
    estado = "Escuta iniciada" if ligada else "Escuta desabilitada"
    servico = "em execução" if servico_ativo else "parado"
    maquina = f"{nome}    {ip}".rstrip()
    return (
        f"Servidor de origem {SERVIDOR_ORIGEM}\n"
        f"Escuta {PORTA}    comando {PORTA_COMANDO}\n"
        f"Este computador {maquina}\n"
        f"Serviço do Windows: {servico}\n"
        f"{estado}"
    )


def disparar(produto: str, destinos: list[tuple[str, str]], ao_log) -> None:
    disparar_lotes([(produto, destinos)], ao_log)


def disparar_lotes(lotes: list[tuple[str, list[tuple[str, str]]]], ao_log) -> None:
    def trabalho() -> None:
        for produto, destinos in lotes:
            for nome, endereco in destinos:
                try:
                    resultado = enviar_atualizacao(endereco, PORTA_COMANDO, produto)
                except OSError as erro:
                    ao_log("ERRO", f"{produto} {nome} ({endereco}): {erro}")
                    continue
                ao_log("INFO", f"{produto} {nome} ({endereco}): {resultado}")

    threading.Thread(target=trabalho, name="uploads-atualizar", daemon=True).start()
