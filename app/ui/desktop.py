"""Abre a página numa janela WebView2. O serviço do Windows não passa por aqui."""
from __future__ import annotations

import sys
import threading
import time
import traceback
from pathlib import Path

import webview

from app.recursos import caminho_icone, preparar_windows
from app.ui.servidor_ui import servir
from app.ui.sessao import Sessao
from app.version import APP_NAME, __version__


def _avisar(texto: str) -> None:
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, texto, APP_NAME, 0x10)
    except Exception:
        return


def _primeiro(selecionado: str | tuple | list | None) -> str:
    if not selecionado:
        return ""
    if isinstance(selecionado, str):
        return selecionado
    return str(selecionado[0])


class _Dialogos:
    """Diálogos de pasta e arquivo chamados pela página."""

    def __init__(self, janela: dict) -> None:
        self._janela = janela

    def escolher_pasta(self, atual: str = "") -> str:
        origem = atual if isinstance(atual, str) else ""
        selecionado = self._janela["ui"].create_file_dialog(webview.FileDialog.FOLDER, directory=origem)
        return _primeiro(selecionado)

    def salvar_texto(self, texto: str, nome: str = "servidores.json") -> str:
        selecionado = self._janela["ui"].create_file_dialog(
            webview.FileDialog.SAVE,
            save_filename=nome or "servidores.json",
            file_types=("JSON (*.json)",),
        )
        destino = _primeiro(selecionado)
        if not destino:
            return ""
        Path(destino).write_text(texto if isinstance(texto, str) else "", encoding="utf-8")
        return destino

    def ler_arquivo(self) -> str:
        selecionado = self._janela["ui"].create_file_dialog(
            webview.FileDialog.OPEN,
            file_types=("JSON (*.json)",),
        )
        origem = _primeiro(selecionado)
        if not origem:
            return ""
        return Path(origem).read_text(encoding="utf-8")


def main(oculto: bool = False) -> int:
    from app.presenca import adquirir, criar_evento_mostrar, esperar_mostrar, pedir_mostrar

    preparar_windows()
    if not adquirir():
        if not oculto:
            pedir_mostrar()
        return 0
    criar_evento_mostrar()
    sessao = Sessao()
    try:
        sessao.iniciar()
    except Exception:
        _avisar(traceback.format_exc())
        raise
    httpd = servir(sessao)
    porta = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, name="uploads-http", daemon=True).start()
    url = f"http://127.0.0.1:{porta}/"
    caixa: dict = {"ui": None}
    dialogos = _Dialogos(caixa)
    icone = caminho_icone()
    janela = webview.create_window(
        f"{APP_NAME}  v{__version__}",
        url,
        js_api=dialogos,
        width=1280,
        height=840,
        min_size=(980, 640),
        resizable=True,
        hidden=oculto,
        text_select=True,
    )
    caixa["ui"] = janela

    def ao_fechar() -> bool:
        if sessao.bandeja_ativa and not sessao.sair.is_set():
            def ocultar() -> None:
                time.sleep(0.05)
                try:
                    janela.hide()
                except Exception:
                    return

            threading.Thread(target=ocultar, name="uploads-ocultar", daemon=True).start()
            return False
        sessao.sair.set()
        return True

    janela.events.closing += ao_fechar

    def abrir() -> None:
        try:
            janela.show()
        except Exception:
            _avisar(traceback.format_exc())

    def sair() -> None:
        sessao.sair.set()
        try:
            janela.destroy()
        except Exception:
            return

    bandeja = None
    try:
        from PIL import Image
        from pystray import Icon, Menu, MenuItem

        imagem = Image.open(icone).convert("RGBA") if icone.is_file() else Image.new("RGB", (64, 64), (15, 110, 92))

        def menu():
            yield MenuItem(sessao.estado()["status"], None, enabled=False)
            yield MenuItem(f"Versão v{__version__}", None, enabled=False)
            yield MenuItem("Abrir", lambda _icone, _item: abrir(), default=True)
            yield MenuItem("Fechar", lambda _icone, _item: sair())

        bandeja = Icon("SourcesUploads", imagem, APP_NAME, Menu(menu))
        threading.Thread(target=bandeja.run, name="uploads-bandeja", daemon=True).start()
        sessao.bandeja_ativa = True
    except Exception:
        sessao.bandeja_ativa = False

    def encerrar() -> None:
        sessao.parar_fundo()
        try:
            janela.destroy()
        except Exception:
            pass
        if bandeja is not None:
            bandeja.stop()
        httpd.shutdown()

    sessao.ao_encerrar = encerrar

    def vigiar() -> None:
        visto = sessao.estado().get("mostrar", 0)
        while not sessao.sair.wait(0.3):
            atual = sessao.estado().get("mostrar", 0)
            if atual != visto:
                visto = atual
                abrir()

    threading.Thread(target=vigiar, name="uploads-mostrar-janela", daemon=True).start()
    threading.Thread(
        target=lambda: esperar_mostrar(sessao.parada, abrir),
        name="uploads-mostrar",
        daemon=True,
    ).start()
    try:
        webview.start(gui="edgechromium", icon=str(icone) if icone.is_file() else None)
    except Exception:
        _avisar(traceback.format_exc())
        return 1
    finally:
        try:
            encerrar()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
