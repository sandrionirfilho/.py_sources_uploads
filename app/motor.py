"""Escuta dos uploads, sem janela. É o que o serviço do Windows mantém no ar."""

from __future__ import annotations

import threading
from pathlib import Path

from app.config import carregar
from app.constantes import PORTAS_ESCUTA
from app.log import registrar
from app.servidor import ServicoUploads


class Motor:
    def __init__(self, dados: Path):
        self.dados = dados
        self.parada = threading.Event()
        self._trava = threading.Lock()
        self.servico: ServicoUploads | None = None
        self._portas: tuple[int, ...] | None = None
        self._falha: str | None = None
        self._falha_pasta: str | None = None

    def executar(self) -> None:
        self._log("INFO", "serviço do Windows iniciado")
        try:
            while not self.parada.is_set():
                try:
                    self._passo()
                except Exception as erro:
                    self._log("ERRO", f"serviço: {erro}")
                if self.parada.wait(0.5):
                    break
        finally:
            self._parar_escuta()
            self._log("INFO", "serviço do Windows encerrado")

    def parar(self) -> None:
        self.parada.set()
        self._parar_escuta()

    def _passo(self) -> None:
        configuracao = carregar(self.dados)
        if not configuracao.escuta:
            self._parar_escuta()
            self._falha = None
            return
        self._garantir_pastas(configuracao)
        portas = PORTAS_ESCUTA
        if self.servico is not None and self._portas == portas:
            return
        self._parar_escuta()
        try:
            servico = ServicoUploads(self.dados, portas[0], self._log, portas)
            servico.iniciar()
        except OSError as erro:
            texto = str(erro)
            if texto != self._falha:
                self._falha = texto
                self._log("ERRO", f"Não foi possível escutar: {erro}")
            return
        with self._trava:
            if self.parada.is_set():
                servico.parar()
                return
            self.servico = servico
            self._portas = portas
            self._falha = None

    def _garantir_pastas(self, configuracao) -> None:
        for fonte in configuracao.fontes:
            try:
                Path(fonte.pasta).mkdir(parents=True, exist_ok=True)
            except OSError as erro:
                texto = f"{fonte.pasta}: {erro}"
                if texto != self._falha_pasta:
                    self._falha_pasta = texto
                    self._log("ERRO", f"não foi possível criar {fonte.pasta}: {erro}")

    def _parar_escuta(self) -> None:
        with self._trava:
            servico = self.servico
            self.servico = None
            self._portas = None
        if servico is not None:
            servico.parar()

    def _log(self, nivel: str, mensagem: str) -> None:
        try:
            registrar(self.dados / "logs", nivel, mensagem)
        except OSError:
            pass
