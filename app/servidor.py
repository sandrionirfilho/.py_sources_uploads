from __future__ import annotations

import json
import socket
import threading

from app.config import carregar, incluir_automatico, pasta_dados
from app.protocolo import atender


def _produto_atendido(texto: str) -> str:
    for prefixo in ("consulta ", "enviado ", "sem instalador de "):
        if texto.startswith(prefixo):
            nome = texto[len(prefixo):].strip()
            if nome and nome != "sem produto":
                return nome
    return ""


class ServicoUploads:
    def __init__(self, dados, porta: int, registrar, portas: tuple[int, ...] | None = None):
        self.dados = dados
        self.porta = porta
        self.portas = portas if portas is not None else (porta,)
        self.registrar = registrar
        self._parar = threading.Event()
        self._sockets: list[socket.socket] = []
        self._threads: list[threading.Thread] = []

    def iniciar(self) -> int:
        abertas: list[socket.socket] = []
        falhas: list[str] = []
        for porta in self.portas:
            soquete = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            soquete.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                soquete.bind(("0.0.0.0", porta))
                soquete.listen(8)
            except OSError as erro:
                soquete.close()
                falhas.append(f"{porta}: {erro}")
                continue
            abertas.append(soquete)
            self.registrar("INFO", f"escuta em 0.0.0.0:{soquete.getsockname()[1]}")
        if not abertas:
            raise OSError("; ".join(falhas))
        for texto in falhas:
            self.registrar("ERRO", f"Não foi possível escutar na porta {texto}")
        self._sockets = abertas
        self.porta = abertas[0].getsockname()[1]
        for soquete in abertas:
            thread = threading.Thread(target=self._loop, args=(soquete,), name="uploads-escuta", daemon=True)
            thread.start()
            self._threads.append(thread)
        return self.porta

    def parar(self) -> None:
        self._parar.set()
        for soquete in self._sockets:
            try:
                soquete.close()
            except OSError:
                pass
        for thread in self._threads:
            thread.join(timeout=3)
        if self._sockets:
            self.registrar("INFO", "escuta encerrada")
        self._sockets = []
        self._threads = []

    def _loop(self, soquete: socket.socket) -> None:
        soquete.settimeout(0.5)
        while not self._parar.is_set():
            try:
                conexao, endereco = soquete.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(
                target=self._atender,
                args=(conexao, endereco[0]),
                name="uploads-cliente",
                daemon=True,
            ).start()

    def _atender(self, conexao: socket.socket, origem: str) -> None:
        with conexao:
            self.registrar("INFO", f"cliente {origem}")
            try:
                configuracao = carregar(pasta_dados(self.dados))
                texto = atender(conexao, configuracao.fontes)
                if texto.startswith(("consulta ", "enviado ", "sem instalador")):
                    nome = incluir_automatico(self.dados, origem, _produto_atendido(texto))
                    if nome:
                        self.registrar("INFO", f"servidor {nome} incluído automaticamente: {origem}")
                self.registrar("INFO", texto)
            except (ConnectionError, OSError, ValueError, json.JSONDecodeError) as erro:
                self.registrar("ERRO", f"falha ao atender {origem}: {erro}")
