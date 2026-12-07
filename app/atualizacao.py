"""Consulta e baixa o instalador deste produto no servidor de atualização."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from app.constantes import PORTA, SERVIDOR_ORIGEM, TAMANHO_BLOCO
from app.version import PRODUTO_ATUALIZACAO, versao_e_maior

SERVIDOR_ATUALIZACAO = SERVIDOR_ORIGEM
PORTA_ATUALIZACAO = PORTA


@dataclass(frozen=True)
class VersaoPublicada:
    versao: str
    arquivo: str
    tamanho: int


def formatar_tempo(segundos: float) -> str:
    total = max(0, int(segundos))
    if total < 60:
        return f"{total}s"
    minutos, resto = divmod(total, 60)
    if minutos < 60:
        return f"{minutos}min {resto}s"
    horas, minutos = divmod(minutos, 60)
    return f"{horas}h {minutos}min"


class Medidor:
    """Velocidade pelos blocos dos últimos 5s. Intervalo menor que 0,05s vale 0."""

    def __init__(self) -> None:
        self.inicio = time.monotonic()
        self.amostras: list[tuple[float, int]] = []

    def marcar(self, recebido: int, total: int) -> dict:
        agora = time.monotonic()
        self.amostras.append((agora, recebido))
        corte = agora - 5
        self.amostras = [item for item in self.amostras if item[0] >= corte]
        velocidade = 0.0
        if len(self.amostras) >= 2:
            intervalo = self.amostras[-1][0] - self.amostras[0][0]
            if intervalo >= 0.05:
                delta = self.amostras[-1][1] - self.amostras[0][1]
                velocidade = (delta / intervalo) / (1024 * 1024)
        if total and recebido >= total:
            estimado = "0s"
        elif velocidade <= 0 or not total:
            estimado = "—"
        else:
            estimado = formatar_tempo((total - recebido) / (velocidade * 1024 * 1024))
        return {
            "velocidade": velocidade,
            "decorrido": formatar_tempo(agora - self.inicio),
            "estimado": estimado,
        }


def consultar(
    host: str = SERVIDOR_ATUALIZACAO,
    porta: int = PORTA_ATUALIZACAO,
    produto: str = PRODUTO_ATUALIZACAO,
    timeout: float = 8,
) -> VersaoPublicada | None:
    with socket.create_connection((host, porta), timeout) as conexao:
        conexao.settimeout(timeout)
        _enviar(conexao, {"op": "consulta", "produto": produto})
        mensagem = _Leitor(conexao).ler_linha()
    publicada = _publicada(mensagem)
    if publicada is None or not versao_e_maior(publicada.versao):
        return None
    return publicada


def baixar(
    destino: Path,
    host: str = SERVIDOR_ATUALIZACAO,
    porta: int = PORTA_ATUALIZACAO,
    produto: str = PRODUTO_ATUALIZACAO,
    timeout: float = 120,
    ao_receber=None,
) -> Path:
    destino.mkdir(parents=True, exist_ok=True)
    with socket.create_connection((host, porta), timeout) as conexao:
        conexao.settimeout(timeout)
        _enviar(conexao, {"op": "baixar", "produto": produto})
        leitor = _Leitor(conexao)
        mensagem = leitor.ler_linha()
        recebida = _publicada(mensagem)
        if recebida is None:
            raise OSError("nenhum instalador publicado")
        parcial = destino / f"{recebida.arquivo}.parcial"
        try:
            with parcial.open("wb") as arquivo:
                leitor.ler_exato(recebida.tamanho, arquivo, ao_receber)
            final = destino / recebida.arquivo
            parcial.replace(final)
        except OSError:
            parcial.unlink(missing_ok=True)
            raise
    limpar_setups_anteriores(destino, manter=final)
    return final


def limpar_setups_anteriores(pasta: Path, manter: Path | None = None) -> None:
    if not pasta.is_dir():
        return
    manter_resolvido = None
    if manter is not None:
        try:
            manter_resolvido = manter.resolve()
        except OSError:
            manter_resolvido = manter
    for item in pasta.iterdir():
        if not item.is_file():
            continue
        nome = item.name.lower()
        if not (nome.endswith("-setup.exe") or nome.endswith(".parcial")):
            continue
        try:
            if manter_resolvido is not None and item.resolve() == manter_resolvido:
                continue
            item.unlink()
        except OSError:
            continue


def comando_instalador(caminho: Path, *, silencioso: bool = False) -> list[str]:
    comando = [str(caminho)]
    if silencioso:
        comando.extend(["/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES", "/CLOSEAPPLICATIONS"])
    return comando


def executar_instalador(caminho: Path, *, silencioso: bool = False) -> None:
    comando = comando_instalador(caminho, silencioso=silencioso)
    if os.name != "nt":
        subprocess.Popen(comando)
        return
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        subprocess.Popen(comando, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, close_fds=True)
    except OSError:
        subprocess.Popen(comando, creationflags=flags, close_fds=True)


def _publicada(mensagem: dict) -> VersaoPublicada | None:
    if mensagem.get("op") == "ausente":
        return None
    if mensagem.get("op") != "versao":
        raise OSError(str(mensagem.get("motivo") or "resposta recusada"))
    nome = _nome_seguro(str(mensagem.get("arquivo", "")))
    return VersaoPublicada(str(mensagem.get("versao", "")), nome, int(mensagem.get("tamanho", 0)))


def _nome_seguro(arquivo: str) -> str:
    nome = Path(arquivo).name
    if not nome or nome != arquivo or not nome.lower().endswith("-setup.exe"):
        raise OSError("arquivo recusado")
    return nome


def _enviar(conexao: socket.socket, mensagem: dict) -> None:
    conexao.sendall((json.dumps(mensagem, ensure_ascii=False) + "\n").encode("utf-8"))


class _Leitor:
    def __init__(self, conexao: socket.socket):
        self.conexao = conexao
        self.sobra = b""

    def ler_linha(self) -> dict:
        while b"\n" not in self.sobra:
            pedaco = self.conexao.recv(TAMANHO_BLOCO)
            if not pedaco:
                raise ConnectionError("conexao encerrada")
            self.sobra += pedaco
        linha, self.sobra = self.sobra.split(b"\n", 1)
        return json.loads(linha.decode("utf-8"))

    def ler_exato(self, quantidade: int, destino, ao_receber=None) -> None:
        faltam = quantidade
        recebido = 0

        def avisar() -> None:
            if ao_receber is not None:
                ao_receber(recebido, quantidade)

        avisar()
        if self.sobra:
            pedaco = self.sobra[:faltam]
            destino.write(pedaco)
            self.sobra = self.sobra[len(pedaco) :]
            faltam -= len(pedaco)
            recebido += len(pedaco)
            avisar()
        while faltam:
            pedaco = self.conexao.recv(min(TAMANHO_BLOCO, faltam))
            if not pedaco:
                raise ConnectionError("conexao encerrada")
            destino.write(pedaco)
            faltam -= len(pedaco)
            recebido += len(pedaco)
            avisar()
