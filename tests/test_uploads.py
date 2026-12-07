import ctypes
import tempfile
import unittest
from pathlib import Path

from app.catalogo import mais_recente, versao_do_nome
from app.config import Configuracao, Fonte, carregar, carregar_servidores, incluir_automatico, salvar
from app.constantes import PORTA, PORTA_COMANDO, PORTAS_ESCUTA
from app.motor import Motor
from app.servico_windows import SERVICE_STATUS, servico_windows_ativo
from app.servidor import ServicoUploads


class Softwares(unittest.TestCase):
    def test_grava_o_software_e_o_disparo_escolhe_quem_tem(self):
        from app.config import Servidor, salvar_servidores, tem_produto

        dados = Path(tempfile.mkdtemp())
        salvar_servidores(dados, [
            Servidor("alfa", "10.0.0.1", ["BKP Transfer"]),
            Servidor("beta", "10.0.0.2", ["SQL Compact"]),
        ])
        lista = carregar_servidores(dados)
        self.assertEqual(lista[0].produtos, ["BKP Transfer"])
        self.assertEqual([item.nome for item in lista if tem_produto(item, "BKP Transfer")], ["alfa"])
        self.assertEqual(incluir_automatico(dados, "10.0.0.2", "BKP Transfer"), None)
        beta = next(item for item in carregar_servidores(dados) if item.nome == "beta")
        self.assertEqual(beta.produtos, ["SQL Compact", "BKP Transfer"])

    def test_marca_varias_linhas_e_ordena(self):
        from app.config import Servidor
        from app.templates.servidores import aplicar_marca

        lista = [
            Servidor("beta", "10.0.0.2", ["SQL Compact"]),
            Servidor("alfa", "10.0.0.1", []),
        ]
        proposta = aplicar_marca(lista, [0, 1], "BKP Transfer", True)
        self.assertEqual(proposta[0].produtos, ["BKP Transfer", "SQL Compact"])
        self.assertEqual(proposta[1].produtos, ["BKP Transfer"])
        self.assertEqual(lista[1].produtos, [])
        proposta = aplicar_marca(proposta, [0], "SQL Compact", False)
        self.assertEqual(proposta[0].produtos, ["BKP Transfer"])


class Catalogo(unittest.TestCase):
    def test_escolhe_a_versao_maior(self):
        pasta = Path(tempfile.mkdtemp())
        (pasta / "BKPTransfer-v0.0.2-Setup.exe").write_bytes(b"antiga")
        (pasta / "BKPTransfer-v0.0.3-Setup.exe").write_bytes(b"nova")
        (pasta / "leia-me.txt").write_text("ignorar", encoding="utf-8")
        self.assertIsNone(versao_do_nome("leia-me.txt"))
        atual = mais_recente(pasta)
        self.assertIsNotNone(atual)
        assert atual is not None
        self.assertEqual(atual.versao, "0.0.3")
        self.assertEqual(atual.tamanho, 4)

    def test_sufixo_b_e_maior_que_a(self):
        pasta = Path(tempfile.mkdtemp())
        (pasta / "BKPTransfer-v0.0.3_a003-Setup.exe").write_bytes(b"a")
        (pasta / "BKPTransfer-v0.0.3_b001-Setup.exe").write_bytes(b"b")
        atual = mais_recente(pasta)
        self.assertIsNotNone(atual)
        assert atual is not None
        self.assertEqual(atual.versao, "0.0.3_b001")
        import sys

        sys.path.insert(0, r"C:\.GIT\.py_bkp_transfer")
        from bkp.atualizacao import versao_e_maior

        self.assertTrue(versao_e_maior("0.0.3_b001", "0.0.3_a003"))
        self.assertFalse(versao_e_maior("0.0.3_a003", "0.0.3_b001"))


class Servico(unittest.TestCase):
    def test_escuta_desligada_fica_gravada_e_o_motor_nao_abre_porta(self):
        pasta = Path(tempfile.mkdtemp())
        salvar(pasta, Configuracao(porta=51551, escuta=False, fontes=[Fonte("BKP Transfer", str(pasta / "up"))]))
        self.assertFalse(carregar(pasta).escuta)
        self.assertEqual(carregar(pasta).porta, PORTA)
        self.assertEqual(PORTA, 51515)
        self.assertEqual(PORTA_COMANDO, 51551)
        self.assertEqual(PORTAS_ESCUTA, (51515,))
        antigo = pasta / "fontes.json"
        antigo.write_text(
            '{"porta": 51551, "fontes": [{"produto": "BKP Transfer", "pasta": "C:\\\\tmp"}]}',
            encoding="utf-8",
        )
        self.assertTrue(carregar(pasta).escuta)
        salvar(pasta, Configuracao(porta=51551, escuta=False, fontes=[Fonte("BKP Transfer", str(pasta / "up"))]))
        motor = Motor(pasta)
        motor._passo()
        self.assertIsNone(motor.servico)

    def test_escuta_abre_as_duas_portas(self):
        import socket

        dados = Path(tempfile.mkdtemp())
        linhas: list[str] = []
        servico = ServicoUploads(dados, 0, lambda _nivel, mensagem: linhas.append(mensagem), (0, 0))
        servico.iniciar()
        try:
            portas = [soquete.getsockname()[1] for soquete in servico._sockets]
            self.assertEqual(len(portas), 2)
            self.assertNotEqual(portas[0], portas[1])
            for porta in portas:
                with socket.create_connection(("127.0.0.1", porta), 2) as conexao:
                    conexao.sendall(b'{"op":"consulta","produto":"ausente"}\n')
                    self.assertIn(b"ausente", conexao.recv(256))
        finally:
            servico.parar()

    def test_consulta_do_servico_nao_quebra(self):
        self.assertEqual(ctypes.sizeof(SERVICE_STATUS), 28)
        self.assertIsInstance(servico_windows_ativo(), bool)


class Reabertura(unittest.TestCase):
    def test_pedido_abre_a_janela_e_some(self):
        import threading
        import time

        from app.reabrir import ARQUIVO, acompanhar

        dados = Path(tempfile.mkdtemp())
        (dados / ARQUIVO).write_text("reabrir", encoding="utf-8")
        parada = threading.Event()
        acompanhar(dados, parada, lambda *_args: None, abrir=lambda: True, intervalo=0.05)
        for _ in range(40):
            if not (dados / ARQUIVO).exists():
                break
            time.sleep(0.05)
        self.assertFalse((dados / ARQUIVO).exists())
        parada.set()


class Entrega(unittest.TestCase):
    def test_consulta_e_baixa_o_instalador(self):
        import sys

        sys.path.insert(0, r"C:\.GIT\.py_bkp_transfer")
        from bkp.atualizacao import baixar, consultar

        pasta = Path(tempfile.mkdtemp())
        dados = Path(tempfile.mkdtemp())
        arquivo = pasta / "BKPTransfer-v0.0.3-Setup.exe"
        arquivo.write_bytes(b"MZ-instalador")
        salvar(dados, Configuracao(porta=0, fontes=[Fonte("BKP Transfer", str(pasta))]))
        linhas: list[str] = []
        servico = ServicoUploads(dados, 0, lambda _nivel, mensagem: linhas.append(mensagem))
        porta = servico.iniciar()
        try:
            publicado = consultar("127.0.0.1", porta, "BKP Transfer")
            self.assertIsNotNone(publicado)
            assert publicado is not None
            self.assertEqual(publicado.versao, "0.0.3")
            destino = Path(tempfile.mkdtemp())
            baixado = baixar("127.0.0.1", porta, "BKP Transfer", destino)
            self.assertEqual(baixado.read_bytes(), b"MZ-instalador")
            servidores = carregar_servidores(dados)
            self.assertEqual(len(servidores), 1)
            self.assertEqual(servidores[0].nome, "Auto_add_01")
            self.assertEqual(servidores[0].endereco, "127.0.0.1")
            consultar("127.0.0.1", porta, "BKP Transfer")
            self.assertEqual(len(carregar_servidores(dados)), 1)
            self.assertEqual(incluir_automatico(dados, "10.8.0.4"), "Auto_add_02")
            self.assertIsNone(incluir_automatico(dados, "10.8.0.4"))
        finally:
            servico.parar()
            self.assertTrue(any("escuta encerrada" in linha for linha in linhas))


class Limpeza(unittest.TestCase):
    def test_a_proxima_abertura_apaga_o_arquivo_baixado(self):
        import sys

        sys.path.insert(0, r"C:\.GIT\.py_bkp_transfer")
        from bkp.atualizacao import apagar_instalador_baixado, gravar_marcador

        dados = Path(tempfile.mkdtemp())
        instalador = Path(tempfile.mkdtemp()) / "BKPTransfer-v0.0.3-Setup.exe"
        instalador.write_bytes(b"setup")
        gravar_marcador(dados, instalador)
        self.assertTrue(apagar_instalador_baixado(dados))
        self.assertFalse(instalador.exists())
        self.assertFalse((dados / "atualizacao.pendente").exists())
