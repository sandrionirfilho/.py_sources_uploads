from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from app.constantes import PASTA_PADRAO, PORTA, PRODUTO_BKP
from app.recursos import pasta_projeto


NOME_VALIDO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


@dataclass
class Servidor:
    nome: str
    endereco: str
    produtos: list[str] = field(default_factory=list)


@dataclass
class Fonte:
    produto: str
    pasta: str
    comando: int = 0


@dataclass
class Configuracao:
    porta: int = PORTA
    escuta: bool = True
    fontes: list[Fonte] = field(default_factory=list)

    @classmethod
    def padrao(cls) -> Configuracao:
        return cls(porta=PORTA, fontes=[Fonte(PRODUTO_BKP, PASTA_PADRAO)])


def numero_comando(fontes: list[Fonte], produto: str) -> int:
    for fonte in fontes:
        if fonte.produto == produto:
            return int(fonte.comando)
    return 0


def disparar_comando(configuracao: Configuracao, produto: str) -> int:
    for fonte in configuracao.fontes:
        if fonte.produto == produto:
            fonte.comando = int(fonte.comando) + 1
            return fonte.comando
    raise ValueError(f"produto {produto} não encontrado")


def _comando(valor) -> int:
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return 0
    return numero if numero > 0 else 0


def pasta_dados(base: Path | None = None) -> Path:
    if base is None:
        base = pasta_projeto() / "dados"
    base.mkdir(parents=True, exist_ok=True)
    return base


def carregar(dados: Path) -> Configuracao:
    caminho = dados / "fontes.json"
    if not caminho.is_file():
        return Configuracao.padrao()
    bruto = json.loads(caminho.read_text(encoding="utf-8-sig"))
    fontes = []
    for item in bruto.get("fontes", []):
        produto = str(item.get("produto", "")).strip()
        pasta = str(item.get("pasta", "")).strip()
        if produto and pasta:
            fontes.append(Fonte(produto, pasta, _comando(item.get("comando", 0))))
    if not fontes:
        fontes = Configuracao.padrao().fontes
    return Configuracao(porta=PORTA, escuta=bool(bruto.get("escuta", True)), fontes=fontes)


def salvar(dados: Path, configuracao: Configuracao) -> None:
    vistos: set[str] = set()
    fontes = []
    for fonte in configuracao.fontes:
        produto = fonte.produto.strip()
        pasta = fonte.pasta.strip()
        if not produto or not pasta:
            raise ValueError("produto e pasta são obrigatórios")
        chave = produto.casefold()
        if chave in vistos:
            raise ValueError(f"O produto {produto} já existe.")
        vistos.add(chave)
        fontes.append({"produto": produto, "pasta": pasta, "comando": int(fonte.comando)})
    if not fontes:
        raise ValueError("informe um caminho de upload")
    pasta_dados(dados)
    (dados / "fontes.json").write_text(
        json.dumps(
            {"porta": int(configuracao.porta), "escuta": bool(configuracao.escuta), "fontes": fontes},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def produtos_marcados(valor) -> list[str]:
    if not isinstance(valor, list):
        return []
    vistos: set[str] = set()
    nomes: list[str] = []
    for item in valor:
        nome = str(item).strip()
        chave = nome.casefold()
        if not nome or chave in vistos:
            continue
        vistos.add(chave)
        nomes.append(nome)
    return nomes


def tem_produto(servidor: Servidor, produto: str) -> bool:
    chave = produto.casefold()
    return any(item.casefold() == chave for item in servidor.produtos)


def registro_servidor(servidor: Servidor) -> dict:
    return {
        "nome": servidor.nome,
        "endereco": servidor.endereco,
        "produtos": list(servidor.produtos),
    }


def carregar_servidores(dados: Path) -> list[Servidor]:
    caminho = dados / "servidores.json"
    if not caminho.is_file():
        return []
    bruto = json.loads(caminho.read_text(encoding="utf-8-sig"))
    if not isinstance(bruto, dict):
        raise ValueError("arquivo sem a lista de servidores")
    servidores = []
    for item in bruto.get("servidores", []):
        if not isinstance(item, dict):
            continue
        nome = str(item.get("nome", "")).strip()
        endereco = str(item.get("endereco", "")).strip()
        if nome and endereco:
            servidores.append(Servidor(nome, endereco, produtos_marcados(item.get("produtos"))))
    return servidores


def salvar_servidores(dados: Path, servidores: list[Servidor]) -> None:
    vistos: set[str] = set()
    lista = []
    for servidor in servidores:
        nome = servidor.nome.strip()
        endereco = servidor.endereco.strip()
        if not NOME_VALIDO.match(nome):
            raise ValueError("nome recusado")
        if not endereco:
            raise ValueError("endereco recusado")
        if nome in vistos:
            raise ValueError(f"O servidor {nome} já existe.")
        vistos.add(nome)
        lista.append(registro_servidor(Servidor(nome, endereco, produtos_marcados(servidor.produtos))))
    pasta_dados(dados)
    texto = json.dumps({"servidores": lista}, ensure_ascii=False, indent=2) + "\n"
    with _reserva(dados):
        (dados / "servidores.json").write_text(texto, encoding="utf-8")


def incluir_automatico(dados: Path, endereco: str, produto: str = "") -> str | None:
    endereco = endereco.strip()
    produto = produto.strip()
    if not endereco:
        return None
    pasta_dados(dados)
    with _reserva(dados):
        servidores = carregar_servidores(dados)
        existente = next((item for item in servidores if item.endereco.casefold() == endereco.casefold()), None)
        if existente is not None:
            if produto and not tem_produto(existente, produto):
                existente.produtos.append(produto)
                _gravar_servidores_reservado(dados, servidores)
            return None
        nome = _proximo_auto(servidores)
        servidores.append(Servidor(nome, endereco, [produto] if produto else []))
        _gravar_servidores_reservado(dados, servidores)
    return nome


def _gravar_servidores_reservado(dados: Path, servidores: list[Servidor]) -> None:
    texto = json.dumps(
        {"servidores": [registro_servidor(item) for item in servidores]},
        ensure_ascii=False,
        indent=2,
    ) + "\n"
    (dados / "servidores.json").write_text(texto, encoding="utf-8")


def mesclar_servidor(
    servidores: list[Servidor],
    indice: int | None,
    nome: str,
    endereco: str,
    produtos: list[str] | None = None,
) -> list[Servidor]:
    nome = nome.strip()
    endereco = endereco.strip()
    if any(item.nome == nome for i, item in enumerate(servidores) if i != indice):
        raise ValueError(f"O servidor {nome} já existe.")
    if any(item.endereco.casefold() == endereco.casefold() for i, item in enumerate(servidores) if i != indice):
        raise ValueError(f"O endereço {endereco} já existe.")
    proposta = [Servidor(item.nome, item.endereco, list(item.produtos)) for item in servidores]
    if indice is None:
        marcados = produtos_marcados(produtos or [])
        proposta.append(Servidor(nome, endereco, marcados))
    else:
        marcados = list(proposta[indice].produtos) if produtos is None else produtos_marcados(produtos)
        proposta[indice] = Servidor(nome, endereco, marcados)
    salvar_valido(proposta)
    return proposta


def salvar_valido(servidores: list[Servidor]) -> None:
    vistos: set[str] = set()
    for servidor in servidores:
        nome = servidor.nome.strip()
        endereco = servidor.endereco.strip()
        if not NOME_VALIDO.match(nome):
            raise ValueError("nome recusado")
        if not endereco:
            raise ValueError("endereco recusado")
        if nome in vistos:
            raise ValueError(f"O servidor {nome} já existe.")
        vistos.add(nome)


def exportar_servidores(servidores: list[Servidor]) -> str:
    lista = [registro_servidor(item) for item in servidores]
    return json.dumps({"servidores": lista}, ensure_ascii=False, indent=2) + "\n"


def importar_servidores(servidores: list[Servidor], texto: str) -> list[Servidor]:
    try:
        bruto = json.loads(texto)
    except json.JSONDecodeError as erro:
        raise ValueError("arquivo sem a lista de servidores") from erro
    if not isinstance(bruto, dict) or not isinstance(bruto.get("servidores"), list):
        raise ValueError("arquivo sem a lista de servidores")
    proposta = [Servidor(item.nome, item.endereco) for item in servidores]
    for item in bruto["servidores"]:
        if not isinstance(item, dict):
            raise ValueError("servidor inválido")
        nome = str(item.get("nome", ""))
        endereco = str(item.get("endereco", ""))
        produtos = produtos_marcados(item.get("produtos")) if "produtos" in item else None
        indice = next((i for i, atual in enumerate(proposta) if atual.nome == nome.strip()), None)
        proposta = mesclar_servidor(proposta, indice, nome, endereco, produtos)
    return proposta


def _proximo_auto(servidores: list[Servidor]) -> str:
    usados = set()
    for servidor in servidores:
        encontrado = re.fullmatch(r"Auto_add_(\d+)", servidor.nome)
        if encontrado:
            usados.add(int(encontrado.group(1)))
    numero = 1
    while numero in usados:
        numero += 1
    return f"Auto_add_{numero:02d}"


def _reserva(dados: Path):
    pasta_dados(dados)
    lock = dados / "servidores.lock"
    prazo = time.time() + 2
    while True:
        try:
            if lock.exists() and time.time() - lock.stat().st_mtime > 10:
                lock.unlink(missing_ok=True)
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_RDWR)
            os.close(fd)
            return _Trava(lock)
        except FileExistsError:
            if time.time() >= prazo:
                raise OSError("lista de servidores ocupada")
            time.sleep(0.02)


class _Trava:
    def __init__(self, caminho: Path):
        self.caminho = caminho

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.caminho.unlink(missing_ok=True)
