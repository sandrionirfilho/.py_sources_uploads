"""Estado da janela. A escuta, as pastas e o disparo continuam nos módulos de domínio."""
from __future__ import annotations

import json
import os
import socket
import threading
import time
from pathlib import Path

from app.atualizacao import (
    PORTA_ATUALIZACAO,
    SERVIDOR_ATUALIZACAO,
    Medidor,
    baixar,
    consultar,
    executar_instalador,
)
from app.config import (
    carregar,
    carregar_servidores,
    pasta_dados,
    produtos_marcados,
    salvar,
    salvar_servidores,
    tem_produto,
)
from app.constantes import PORTA, PORTAS_ESCUTA
from app.log import registrar
from app.recursos import pasta_projeto
from app.servico_windows import servico_windows_ativo
from app.servidor import ServicoUploads
from app.templates import caminhos, escuta, logs, servidores, versoes
from app.version import APP_NAME, COMPANY, SECTOR, __version__


def _maquina() -> tuple[str, str]:
    nome = socket.gethostname()
    ip = ""
    try:
        sonda = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sonda.connect(("8.8.8.8", 80))
        ip = sonda.getsockname()[0]
        sonda.close()
    except OSError:
        pass
    return nome, ip


class Sessao:
    def __init__(self) -> None:
        self.dados = pasta_dados()
        self.configuracao = carregar(self.dados)
        self.servidores_lista = carregar_servidores(self.dados)
        self._vistos = [(item.nome, item.endereco, tuple(item.produtos)) for item in self.servidores_lista]
        self.servico: ServicoUploads | None = None
        self.tema, self.silenciosa = self._ler_aparencia()
        self.hostname, self.ip = _maquina()
        self.logs_memoria: list[str] = []
        self.avisos: list[dict] = []
        self._aviso_id = 0
        self._mostrar = 0
        self.bandeja_ativa = False
        self.ao_encerrar = None
        self.sair = threading.Event()
        self.parada = threading.Event()
        self._lock = threading.Lock()
        self._buscando = False
        self._baixando = False
        self.atualizacao: dict = {"estado": ""}
        self._medidor: Medidor | None = None

    def iniciar(self) -> None:
        resultado = self.ligar()
        if resultado and resultado.get("erro"):
            self._aviso(APP_NAME, resultado["erro"])
        self.consultar_atualizacao(False)
        threading.Thread(target=self._vigiar_servidores, name="uploads-servidores", daemon=True).start()

    def _caminho_aparencia(self) -> Path:
        return self.dados / "aparencia.json"

    def _ler_aparencia(self) -> tuple[str, bool]:
        try:
            bruto = json.loads(self._caminho_aparencia().read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, TypeError, AttributeError):
            return "claro", True
        if not isinstance(bruto, dict):
            return "claro", True
        tema = str(bruto.get("tema") or "claro")
        if tema not in ("claro", "escuro"):
            tema = "claro"
        silenciosa = bruto.get("atualizacao_silenciosa", True)
        return tema, bool(silenciosa)

    def _gravar_aparencia(self) -> None:
        try:
            self._caminho_aparencia().write_text(
                json.dumps(
                    {"tema": self.tema, "atualizacao_silenciosa": self.silenciosa},
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
        except OSError:
            return

    def definir_tema(self, tema: str) -> dict:
        if tema not in ("claro", "escuro"):
            return {"ok": False, "erro": "Tema recusado."}
        self.tema = tema
        self._gravar_aparencia()
        return {"ok": True}

    def definir_silencio(self, ligada: bool) -> dict:
        self.silenciosa = bool(ligada)
        self._gravar_aparencia()
        return {"ok": True, "silenciosa": self.silenciosa}

    def pedir_mostrar(self) -> None:
        self._mostrar += 1

    def _aviso(self, titulo: str, texto: str) -> None:
        self._aviso_id += 1
        self.avisos.append({"id": self._aviso_id, "titulo": titulo, "texto": texto})
        self.avisos = self.avisos[-8:]

    def _log(self, nivel: str, mensagem: str) -> None:
        if servico_windows_ativo():
            registrar(self.dados / "logs", nivel, mensagem)
            return
        self.logs_memoria.append(f"{nivel}  {mensagem}")
        self.logs_memoria = self.logs_memoria[-400:]

    def _ligada(self) -> bool:
        return self.servico is not None or (servico_windows_ativo() and self.configuracao.escuta)

    def _recarregar_servidores(self) -> None:
        try:
            lista = carregar_servidores(self.dados)
        except (OSError, ValueError):
            return
        vistos = [(item.nome, item.endereco, tuple(item.produtos)) for item in lista]
        if vistos == self._vistos:
            return
        self.servidores_lista = lista
        self._vistos = vistos

    def _vigiar_servidores(self) -> None:
        while not self.parada.is_set():
            time.sleep(2)
            self._recarregar_servidores()

    def estado(self) -> dict:
        self._recarregar_servidores()
        with self._lock:
            atualizacao = dict(self.atualizacao)
        return {
            "ok": True,
            "tema": self.tema,
            "status": "Escuta iniciada" if self._ligada() else "Escuta desabilitada",
            "status_ok": self._ligada(),
            "versao": __version__,
            "app": APP_NAME,
            "empresa": COMPANY,
            "setor": SECTOR,
            "escuta": escuta.texto(self._ligada(), servico_windows_ativo(), self.hostname, self.ip),
            "fontes": caminhos.linhas(self.configuracao),
            "servidores": servidores.linhas(self.servidores_lista),
            "atualizacao": atualizacao,
            "avisos": list(self.avisos),
            "mostrar": self._mostrar,
            "silenciosa": self.silenciosa,
        }

    def arquivos(self, indice: int) -> dict:
        if not 0 <= indice < len(self.configuracao.fontes):
            return {"ok": True, "linhas": []}
        return {"ok": True, "linhas": caminhos.arquivos(self.configuracao.fontes[indice])}

    def _gravar_fontes(self) -> dict | None:
        try:
            salvar(self.dados, self.configuracao)
        except ValueError as erro:
            return {"ok": False, "erro": str(erro)}
        self._log("INFO", "caminhos gravados")
        return None

    def adicionar_caminho(self, produto: str, pasta: str) -> dict:
        antes = list(self.configuracao.fontes)
        try:
            caminhos.adicionar(self.configuracao, produto, pasta)
        except ValueError as erro:
            return {"ok": False, "erro": str(erro)}
        falha = self._gravar_fontes()
        if falha:
            self.configuracao.fontes = antes
            return falha
        return {"ok": True, "indice": len(self.configuracao.fontes) - 1}

    def salvar_caminho(self, indice: int, produto: str, pasta: str) -> dict:
        antes = list(self.configuracao.fontes)
        antigo = antes[indice].produto if 0 <= indice < len(antes) else ""
        try:
            caminhos.salvar(self.configuracao, indice, produto, pasta)
        except ValueError as erro:
            return {"ok": False, "erro": str(erro)}
        falha = self._gravar_fontes()
        if falha:
            self.configuracao.fontes = antes
            return falha
        novo = self.configuracao.fontes[indice].produto
        if antigo and antigo.casefold() != novo.casefold():
            self._trocar_produto(antigo, novo)
        return {"ok": True, "indice": indice}

    def remover_caminho(self, indice: int, confirmar: bool) -> dict:
        if not confirmar:
            return {"ok": False, "confirmar": {"titulo": APP_NAME, "texto": "Remover este caminho?"}}
        antes = list(self.configuracao.fontes)
        antigo = antes[indice].produto if 0 <= indice < len(antes) else ""
        try:
            caminhos.remover(self.configuracao, indice)
        except ValueError as erro:
            return {"ok": False, "erro": str(erro)}
        falha = self._gravar_fontes()
        if falha:
            self.configuracao.fontes = antes
            return falha
        if antigo:
            self._trocar_produto(antigo, "")
        return {"ok": True}

    def _trocar_produto(self, antigo: str, novo: str) -> None:
        try:
            lista = carregar_servidores(self.dados)
        except (OSError, ValueError):
            return
        chave = antigo.casefold()
        mudou = False
        for item in lista:
            ajustados = []
            for nome in item.produtos:
                if nome.casefold() != chave:
                    ajustados.append(nome)
                elif novo:
                    ajustados.append(novo)
            normalizados = produtos_marcados(ajustados)
            if normalizados != item.produtos:
                item.produtos = normalizados
                mudou = True
        if not mudou:
            return
        falha = self._gravar_servidores(lista)
        if falha:
            self._log("ERRO", falha.get("erro", "não foi possível gravar os softwares"))

    def _gravar_servidores(self, lista) -> dict | None:
        try:
            salvar_servidores(self.dados, lista)
        except (OSError, ValueError) as erro:
            return {"ok": False, "erro": str(erro)}
        self.servidores_lista = lista
        self._vistos = [(item.nome, item.endereco, tuple(item.produtos)) for item in lista]
        return None

    def adicionar_servidor(self, nome: str, endereco: str, produtos: list[str] | None = None) -> dict:
        try:
            atuais = carregar_servidores(self.dados)
            proposta = servidores.adicionar(atuais, nome, endereco, produtos)
        except ValueError as erro:
            return {"ok": False, "erro": str(erro)}
        falha = self._gravar_servidores(proposta)
        if falha:
            return falha
        self._log("INFO", "servidor adicionado")
        return {"ok": True}

    def salvar_servidor(self, indice: int, nome: str, endereco: str, produtos: list[str] | None = None) -> dict:
        try:
            atuais = carregar_servidores(self.dados)
            proposta = servidores.salvar(atuais, indice, nome, endereco, produtos)
        except ValueError as erro:
            return {"ok": False, "erro": str(erro)}
        falha = self._gravar_servidores(proposta)
        if falha:
            return falha
        self._log("INFO", "servidor salvo")
        return {"ok": True}

    def remover_servidor(self, indice: int, confirmar: bool) -> dict:
        if not confirmar:
            return {"ok": False, "confirmar": {"titulo": APP_NAME, "texto": "Remover este servidor?"}}
        try:
            atuais = carregar_servidores(self.dados)
            proposta = servidores.remover(atuais, indice)
        except ValueError as erro:
            return {"ok": False, "erro": str(erro)}
        falha = self._gravar_servidores(proposta)
        if falha:
            return falha
        self._log("INFO", "servidor removido")
        return {"ok": True}

    def exportar_servidores(self) -> dict:
        try:
            texto = servidores.exportar(self.servidores_lista)
        except ValueError as erro:
            return {"ok": False, "erro": str(erro)}
        return {"ok": True, "texto": texto}

    def importar_servidores(self, texto: str) -> dict:
        try:
            proposta = servidores.importar(self.servidores_lista, texto)
        except (OSError, ValueError) as erro:
            return {"ok": False, "erro": str(erro)}
        falha = self._gravar_servidores(proposta)
        if falha:
            return falha
        self._log("INFO", "servidores importados")
        return {"ok": True}

    def _garantir_pastas(self) -> None:
        for fonte in self.configuracao.fontes:
            try:
                Path(fonte.pasta).mkdir(parents=True, exist_ok=True)
            except OSError as erro:
                self._log("ERRO", f"não foi possível criar {fonte.pasta}: {erro}")

    def ligar(self) -> dict:
        self.configuracao.escuta = True
        falha = self._gravar_fontes()
        if falha:
            return falha
        self._garantir_pastas()
        if servico_windows_ativo():
            if self.servico is not None:
                self.servico.parar()
                self.servico = None
            self._log("INFO", "escuta a cargo do serviço do Windows")
            return {"ok": True}
        if self.servico is not None:
            return {"ok": True}
        try:
            self.servico = ServicoUploads(self.dados, PORTAS_ESCUTA[0], self._log, PORTAS_ESCUTA)
            self.servico.iniciar()
        except OSError as erro:
            self.servico = None
            return {"ok": False, "erro": f"Não foi possível escutar na porta {PORTA}.\n{erro}"}
        return {"ok": True}

    def parar(self) -> dict:
        self.configuracao.escuta = False
        falha = self._gravar_fontes()
        if falha:
            return falha
        if self.servico is not None:
            self.servico.parar()
            self.servico = None
        if servico_windows_ativo():
            self._log("INFO", "escuta desligada no serviço do Windows")
        else:
            self._log("INFO", "escuta desligada")
        return {"ok": True}

    def disparar(self, indice: int) -> dict:
        if not 0 <= indice < len(self.configuracao.fontes):
            return {"ok": False, "erro": "Selecione o produto que receberá o comando."}
        produto = self.configuracao.fontes[indice].produto
        try:
            destinos_lista = carregar_servidores(self.dados)
        except (OSError, ValueError) as erro:
            return {"ok": False, "erro": str(erro)}
        destinos = [(item.nome, item.endereco) for item in destinos_lista if tem_produto(item, produto)]
        if not destinos:
            return {"ok": False, "erro": f"Nenhum servidor está marcado com {produto}."}
        escuta.disparar(produto, destinos, self._log)
        return {"ok": True}

    def disparar_marcados(self) -> dict:
        try:
            destinos_lista = carregar_servidores(self.dados)
        except (OSError, ValueError) as erro:
            return {"ok": False, "erro": str(erro)}
        lotes = []
        for fonte in self.configuracao.fontes:
            destinos = [(item.nome, item.endereco) for item in destinos_lista if tem_produto(item, fonte.produto)]
            if destinos:
                lotes.append((fonte.produto, destinos))
        if not lotes:
            return {"ok": False, "erro": "Nenhum servidor está marcado com um software."}
        escuta.disparar_lotes(lotes, self._log)
        return {"ok": True}

    def marcar_servidores(self, indices: list[int], produto: str, marcado: bool) -> dict:
        try:
            atuais = carregar_servidores(self.dados)
            proposta = servidores.aplicar_marca(atuais, indices, produto, marcado)
        except (TypeError, ValueError) as erro:
            return {"ok": False, "erro": str(erro)}
        falha = self._gravar_servidores(proposta)
        if falha:
            return falha
        return {"ok": True}

    def ler_logs(self) -> dict:
        if servico_windows_ativo():
            texto = logs.texto_arquivo(self.dados / "logs" / "uploads.log")
        else:
            texto = logs.texto_memoria(self.logs_memoria)
        return {"ok": True, "texto": texto}

    def ler_versoes(self) -> dict:
        return {
            "ok": True,
            "atual": __version__,
            "historico": versoes.historico(),
            "silenciosa": self.silenciosa,
        }

    def consultar_atualizacao(self, avisar: bool) -> dict:
        if self._buscando or self._baixando:
            return {"ok": True}
        self._buscando = True

        def trabalho() -> None:
            try:
                publicada = consultar()
            except OSError as erro:
                self._buscando = False
                with self._lock:
                    if self.atualizacao.get("estado") == "disponivel":
                        self.atualizacao = {"estado": ""}
                if avisar:
                    self._aviso(
                        "Atualização",
                        f"Não foi possível consultar {SERVIDOR_ATUALIZACAO}:{PORTA_ATUALIZACAO}.\n{erro}",
                    )
                return
            self._buscando = False
            if publicada is None:
                with self._lock:
                    if self.atualizacao.get("estado") == "disponivel":
                        self.atualizacao = {"estado": ""}
                if avisar:
                    self._aviso("Atualização", f"A v{__version__} já é a mais recente.")
                return
            with self._lock:
                self.atualizacao = {
                    "estado": "disponivel",
                    "versao": publicada.versao,
                    "recebido": 0,
                    "total": 0,
                    "arquivo": "",
                    "decorrido": "0s",
                    "estimado": "—",
                    "velocidade": 0,
                    "mensagem": "",
                }

        threading.Thread(target=trabalho, name="uploads-consulta", daemon=True).start()
        return {"ok": True}

    def baixar_atualizacao(self, confirmar: bool) -> dict:
        with self._lock:
            versao = str(self.atualizacao.get("versao") or "")
            estado = self.atualizacao.get("estado")
        if estado != "disponivel" or not versao:
            return {"ok": False, "erro": "Nenhuma atualização pendente."}
        if not confirmar:
            return {
                "ok": False,
                "confirmar": {"titulo": "Atualização", "texto": versoes.confirmacao(versao, self.silenciosa)},
            }
        if self._baixando:
            return {"ok": True}

        def trabalho() -> None:
            self._baixando = True
            destino = pasta_projeto() / "temporario" / "atualizacao"
            self._medidor = Medidor()
            try:
                def ao_receber(recebido: int, total: int) -> None:
                    medida = self._medidor.marcar(recebido, total) if self._medidor else {}
                    with self._lock:
                        self.atualizacao["estado"] = "baixando"
                        self.atualizacao["recebido"] = recebido
                        self.atualizacao["total"] = total
                        self.atualizacao.update(medida)

                caminho = baixar(destino, ao_receber=ao_receber)
            except OSError as erro:
                with self._lock:
                    self.atualizacao["estado"] = "erro"
                    self.atualizacao["mensagem"] = str(erro)
                self._baixando = False
                return
            with self._lock:
                self.atualizacao["estado"] = "abrindo"
                self.atualizacao["arquivo"] = caminho.name
                self.atualizacao["recebido"] = self.atualizacao.get("total") or 0
                self.atualizacao["estimado"] = "0s"
            time.sleep(0.6)
            executar_instalador(caminho, silencioso=self.silenciosa)
            if self.ao_encerrar:
                self.ao_encerrar()
            os._exit(0)

        threading.Thread(target=trabalho, name="uploads-baixar", daemon=True).start()
        return {"ok": True}

    def fechar_janela(self) -> dict:
        if not self.bandeja_ativa:
            self.sair.set()
            return {"ok": True, "acao": "encerrar"}
        return {"ok": True, "acao": "ocultar"}

    def parar_fundo(self) -> None:
        self.parada.set()
        self.sair.set()
        if self.servico is not None:
            self.servico.parar()
            self.servico = None
