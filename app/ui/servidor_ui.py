"""HTTP local que a página WebView2 usa como interface."""
from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from app.ui.sessao import Sessao


def _produtos(dados: dict) -> list[str]:
    bruto = dados.get("produtos")
    if not isinstance(bruto, list):
        return []
    return [str(item) for item in bruto]


def pasta_web() -> Path:
    aqui = Path(__file__).resolve().parent / "web"
    if (aqui / "index.html").is_file():
        return aqui
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS")) / "app" / "ui" / "web"
    return aqui


class _Servidor(ThreadingHTTPServer):
    sessao: Sessao
    web: Path


class _Pedido(BaseHTTPRequestHandler):
    server: _Servidor

    def log_message(self, formato: str, *args) -> None:
        return

    def do_GET(self) -> None:
        self._atender("GET")

    def do_POST(self) -> None:
        self._atender("POST")

    def _atender(self, metodo: str) -> None:
        url = urlparse(self.path)
        if url.path.startswith("/api/"):
            self._api(metodo, url.path, parse_qs(url.query))
            return
        self._arquivo(url.path)

    def _corpo(self) -> dict:
        tamanho = int(self.headers.get("Content-Length") or 0)
        if tamanho <= 0:
            return {}
        bruto = self.rfile.read(tamanho)
        if not bruto:
            return {}
        dados = json.loads(bruto.decode("utf-8"))
        if not isinstance(dados, dict):
            raise ValueError("JSON inválido.")
        return dados

    def _api(self, metodo: str, caminho: str, query: dict) -> None:
        try:
            dados = self._corpo() if metodo == "POST" else {}
            resposta = self._rota(metodo, caminho, query, dados)
            status = 200
        except json.JSONDecodeError:
            resposta = {"ok": False, "erro": "JSON inválido."}
            status = 400
        except Exception as exc:
            resposta = {"ok": False, "erro": str(exc)}
            status = 500
        payload = json.dumps(resposta, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _rota(self, metodo: str, caminho: str, query: dict, dados: dict) -> dict:
        sessao = self.server.sessao
        if caminho == "/api/estado":
            return sessao.estado()
        if caminho == "/api/tema" and metodo == "POST":
            return sessao.definir_tema(str(dados.get("tema") or ""))
        if caminho == "/api/caminhos/adicionar" and metodo == "POST":
            return sessao.adicionar_caminho(str(dados.get("produto") or ""), str(dados.get("pasta") or ""))
        if caminho == "/api/caminhos/salvar" and metodo == "POST":
            return sessao.salvar_caminho(int(dados.get("indice") or 0), str(dados.get("produto") or ""), str(dados.get("pasta") or ""))
        if caminho == "/api/caminhos/remover" and metodo == "POST":
            return sessao.remover_caminho(int(dados.get("indice") or 0), bool(dados.get("confirmar")))
        if caminho == "/api/caminhos/arquivos":
            bruto = (query.get("indice") or ["-1"])[0]
            try:
                indice = int(bruto)
            except ValueError:
                indice = -1
            return sessao.arquivos(indice)
        if caminho == "/api/servidores/adicionar" and metodo == "POST":
            return sessao.adicionar_servidor(
                str(dados.get("nome") or ""),
                str(dados.get("endereco") or ""),
                _produtos(dados),
            )
        if caminho == "/api/servidores/salvar" and metodo == "POST":
            return sessao.salvar_servidor(
                int(dados.get("indice") or 0),
                str(dados.get("nome") or ""),
                str(dados.get("endereco") or ""),
                _produtos(dados) if "produtos" in dados else None,
            )
        if caminho == "/api/servidores/marcar" and metodo == "POST":
            bruto = dados.get("indices")
            indices = [int(item) for item in bruto] if isinstance(bruto, list) else []
            return sessao.marcar_servidores(indices, str(dados.get("produto") or ""), bool(dados.get("marcado")))
        if caminho == "/api/servidores/remover" and metodo == "POST":
            return sessao.remover_servidor(int(dados.get("indice") or 0), bool(dados.get("confirmar")))
        if caminho == "/api/servidores/exportar" and metodo == "POST":
            return sessao.exportar_servidores()
        if caminho == "/api/servidores/importar" and metodo == "POST":
            return sessao.importar_servidores(str(dados.get("texto") or ""))
        if caminho == "/api/escuta/ligar" and metodo == "POST":
            return sessao.ligar()
        if caminho == "/api/escuta/parar" and metodo == "POST":
            return sessao.parar()
        if caminho == "/api/escuta/disparar" and metodo == "POST":
            return sessao.disparar(int(dados.get("indice") if dados.get("indice") is not None else -1))
        if caminho == "/api/escuta/disparar-marcados" and metodo == "POST":
            return sessao.disparar_marcados()
        if caminho == "/api/logs":
            return sessao.ler_logs()
        if caminho == "/api/versoes":
            return sessao.ler_versoes()
        if caminho == "/api/versoes/silencio" and metodo == "POST":
            return sessao.definir_silencio(bool(dados.get("ligada")))
        if caminho == "/api/atualizacao/consultar" and metodo == "POST":
            return sessao.consultar_atualizacao(bool(dados.get("avisar")))
        if caminho == "/api/atualizacao/baixar" and metodo == "POST":
            return sessao.baixar_atualizacao(bool(dados.get("confirmar")))
        if caminho == "/api/janela/fechar" and metodo == "POST":
            return sessao.fechar_janela()
        return {"ok": False, "erro": "Rota não encontrada."}

    def _arquivo(self, caminho: str) -> None:
        relativo = "index.html" if caminho in ("", "/") else caminho.lstrip("/")
        if ".." in relativo.replace("\\", "/").split("/"):
            self.send_error(404)
            return
        arquivo = (self.server.web / relativo).resolve()
        raiz = self.server.web.resolve()
        try:
            arquivo.relative_to(raiz)
        except ValueError:
            self.send_error(404)
            return
        if not arquivo.is_file():
            self.send_error(404)
            return
        tipo = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".png": "image/png",
            ".ico": "image/x-icon",
        }.get(arquivo.suffix.lower(), "application/octet-stream")
        conteudo = arquivo.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(conteudo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(conteudo)


def servir(sessao: Sessao) -> _Servidor:
    servidor = _Servidor(("127.0.0.1", 0), _Pedido)
    servidor.sessao = sessao
    servidor.web = pasta_web()
    return servidor
