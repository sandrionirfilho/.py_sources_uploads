"""Versão do Sources Uploads.

Esquema vX.Y.Z, com sufixo opcional em Z.
VERSION_HISTORY: mais novo primeiro. Cada entrada: versão, data (DD/MM/YYYY), descrição.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final, NamedTuple


class VersionEntry(NamedTuple):
    version: str
    date: str
    description: str


__version__ = "0.1.201"
VERSAO_EXIBICAO = f"v{__version__}"

APP_NAME = "Sources Uploads"
COMPANY = "Bom Futuro Energia"
SECTOR = "Automação"
APP_EXE = "SourcesUploads.exe"
PRODUTO_ATUALIZACAO = APP_NAME

VERSION_HISTORY: Final[tuple[VersionEntry, ...]] = (
    VersionEntry(
        "0.1.201",
        "07/12/2026",
        "A tela Caminhos passa a se chamar Produtos.\n"
        "Em Servidores, cada software é uma coluna com check. O título marca a coluna e as linhas selecionadas recebem o mesmo check.\n"
        "A última coluna da grade ocupa o espaço até a borda do quadro.",
    ),
    VersionEntry(
        "0.1.200",
        "07/12/2026",
        "Cada servidor grava os softwares que possui.\n"
        "Forçar atualização envia o comando só a quem está marcado com o produto escolhido em Caminhos.",
    ),
    VersionEntry(
        "0.1.102",
        "07/12/2026",
        "A janela passa a ser o WebView2, aberto pelo pywebview.\n"
        "Forçar atualização fica em Servidores e em Escuta, e envia o comando à porta 51551.",
    ),
    VersionEntry(
        "0.1.101",
        "07/12/2026",
        "A tela passa a ser a página Neutralino, com Claro, Escuro, botões e grades.\n"
        "O popup de atualização pede confirmação e mostra barra, velocidade, decorrido e estimado.\n"
        "A escuta continua na porta 51515 e o disparo na 51551.",
    ),
    VersionEntry(
        "v0.1.100",
        "03/12/2026",
        "Interface em Flet, no visual do SQL Compact: cabeçalho, pílulas, tema claro e escuro, cartões e rodapé.\n"
        "Caminhos, servidores, escuta, logs e versões ficam em telas separadas.\n"
        "A entrada é main.py. O pacote é app, com static e templates à parte.\n"
        "Fechar a janela continua levando o programa para a bandeja.",
    ),
    VersionEntry(
        "v0.1.012",
        "19/11/2026",
        "Depois da atualização, o programa vai para a bandeja.\n"
        "A tela abre pelo menu Abrir da bandeja ou pelo atalho da área de trabalho.\n"
        "Só uma janela fica aberta nesta sessão.",
    ),
    VersionEntry(
        "v0.1.011",
        "18/11/2026",
        "A escuta dos pedidos de atualização fica só na porta 51515.\n"
        "Disparar atualização continua enviando o comando para a porta 51551 de cada BKP Transfer.",
    ),
    VersionEntry(
        "v0.1.010",
        "18/11/2026",
        "A escuta dos pedidos de atualização fica nas portas 51515 e 51551.\n"
        "A 51551 atende os BKP Transfer que ainda pedem o instalador nela.\n"
        "Disparar atualização envia o comando para a porta 51551 de cada BKP Transfer.\n"
        "A instalação libera as portas 51515 e 51551.\n"
        "Depois da instalação silenciosa, a janela abre de novo para quem está logado.",
    ),
    VersionEntry(
        "v0.1.003",
        "18/11/2026",
        "A instalação encerra o serviço e o programa em execução antes de substituir os arquivos.",
    ),
    VersionEntry(
        "v0.1.002",
        "18/11/2026",
        "Quem pede atualização entra na lista como Auto_add_NN, se o endereço ainda não estiver nela.\n"
        "Disparar atualização força, um por vez, os endereços dessa lista.",
    ),
    VersionEntry(
        "v0.1.001",
        "12/11/2026",
        "Disparar atualização grava um comando na porta 51551.\n"
        "O BKP Transfer em serviço lê esse comando, baixa a versão maior e instala sem usuário logado.",
    ),
    VersionEntry(
        "v0.1.0",
        "12/11/2026",
        "O Sources Uploads roda como serviço do Windows e mantém a escuta sem usuário logado.\n"
        "A janela continua para os caminhos publicados. Parar e iniciar a escuta vale para o serviço.",
    ),
    VersionEntry(
        "v0.0.1",
        "11/11/2026",
        "Servidor de uploads no EP-DCM-AUT01, porta 51551.\n"
        "A tela define a pasta de cada produto. O BKP Transfer busca o instalador de versão maior.",
    ),
)


def versao_numerica_windows(versao: str | None = None) -> tuple[int, int, int, int]:
    texto = (versao or __version__).removeprefix("v")
    base, _, sufixo = texto.partition("_")
    partes = [int(item) for item in base.split(".") if item.isdigit()]
    while len(partes) < 3:
        partes.append(0)
    if any(not item.isdigit() for item in base.split(".") if item):
        raise ValueError("versão recusada")
    digitos = "".join(re.findall(r"\d+", sufixo))
    extra = int(digitos) if digitos else 0
    return (partes[0], partes[1], partes[2], extra)


def versao_e_maior(remota: str, local: str | None = None) -> bool:
    return chave_versao(remota) > chave_versao(local or __version__)


def chave_versao(versao: str) -> tuple[int, int, int, str, int]:
    texto = versao.removeprefix("v")
    base, _, sufixo = texto.partition("_")
    partes = [int(item) for item in base.split(".") if item.isdigit()]
    while len(partes) < 3:
        partes.append(0)
    letras = "".join(re.findall(r"[A-Za-z]+", sufixo)).casefold()
    numeros = int("".join(re.findall(r"\d+", sufixo)) or "0")
    return (partes[0], partes[1], partes[2], letras, numeros)


def gravar_info_versao(destino: Path) -> None:
    maior, menor, correcao, extra = versao_numerica_windows()
    conteudo = f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({maior}, {menor}, {correcao}, {extra}),
    prodvers=({maior}, {menor}, {correcao}, {extra}),
    mask=0x3F,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '041604B0',
        [
          StringStruct('CompanyName', '{COMPANY}'),
          StringStruct('FileDescription', '{APP_NAME}'),
          StringStruct('FileVersion', '{__version__}'),
          StringStruct('InternalName', 'SourcesUploads'),
          StringStruct('LegalCopyright', '{COMPANY}'),
          StringStruct('OriginalFilename', '{APP_EXE}'),
          StringStruct('ProductName', '{APP_NAME}'),
          StringStruct('ProductVersion', '{VERSAO_EXIBICAO}'),
          StringStruct('Comments', '{SECTOR}'),
        ]
      )
    ]),
    VarFileInfo([VarStruct('Translation', [1046, 1200])])
  ]
)
"""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(conteudo, encoding="utf-8")
