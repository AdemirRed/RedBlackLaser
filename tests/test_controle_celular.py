"""Controle pelo celular: PIN obrigatório, comandos validados, PARAR chega na conexão, estado em JSON."""
import json
import os
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from redblack import conexao as cx  # noqa: E402
from redblack.ui import controle_celular as cc  # noqa: E402
from redblack.ui.main_window import MainWindow  # noqa: E402

app = QApplication.instance() or QApplication([])


class ConexaoFalsa:
    estado, controle, trabalho, trabalho_ok, _job, status, progresso = cx.CONECTADO, True, cx.TRABALHO_RODANDO, 5, [1] * 10, None, 0.5
    posicao = (12.0, 34.0)

    def __init__(self):
        self.chamadas = []

    def parar(self):
        self.chamadas.append("parar")

    def pausar(self):
        self.chamadas.append("pausar")

    def jog(self, *a):
        raise cx.ComandoProibido("Há um trabalho em andamento: pause/pare antes.")

    def __getattr__(self, nome):  # o resto do que a tela consulta não importa aqui
        return lambda *a, **k: None


class ControleCelularTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.win = MainWindow(QSettings(os.path.join(self.tmp.name, "t.ini"), QSettings.IniFormat))
        self.win.ask_save = lambda: "discard"
        self.win._atualizar_maquina = lambda: None
        self.win.conexao = ConexaoFalsa()
        self.cc = cc.ControleCelular(self.win, porta=0)
        self.base = f"http://127.0.0.1:{self.cc.porta}"

    def tearDown(self):
        self.cc.parar()
        self.win.close()
        self.tmp.cleanup()

    def pedir(self, rota, corpo=None, pin=None):
        req = urllib.request.Request(self.base + rota, data=None if corpo is None else json.dumps(corpo).encode(),
                                     headers={"X-PIN": pin or self.cc.pin, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=3) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, b""

    def processar(self):
        fim = time.monotonic() + 1.0
        while time.monotonic() < fim:
            app.processEvents()
            time.sleep(0.02)

    def test_pagina_abre_sem_pin_mas_estado_exige_pin(self):
        self.assertEqual(self.pedir("/", pin="x")[0], 200)
        self.assertEqual(self.pedir("/estado", pin="000000" if self.cc.pin != "000000" else "111111")[0], 401)
        cod, corpo = self.pedir("/estado")
        self.assertEqual(cod, 200)
        e = json.loads(corpo)
        self.assertEqual((e["trabalho"], e["linha"], e["total"], e["pos"]), (cx.TRABALHO_RODANDO, 5, 10, [12.0, 34.0]))

    def test_parar_e_pausar_chegam_na_conexao(self):
        self.assertEqual(self.pedir("/cmd", {"acao": "pausar"})[0], 200)
        self.assertEqual(self.pedir("/cmd", {"acao": "parar"})[0], 200)
        self.processar()
        self.assertEqual(self.win.conexao.chamadas, ["pausar", "parar"])

    def test_comando_invalido_recusado(self):
        for c in ({"acao": "iniciar"}, {"acao": "jog", "dx": 5, "dy": 0, "passo": 10},
                  {"acao": "jog", "dx": 1, "dy": 0, "passo": 999}, {"acao": "jog", "dx": 0, "dy": 0, "passo": 10}):
            self.assertEqual(self.pedir("/cmd", c)[0], 400, c)

    def test_mover_com_trabalho_rodando_e_recusado_e_avisado(self):
        self.assertEqual(self.pedir("/cmd", {"acao": "jog", "dx": 1, "dy": 0, "passo": 10})[0], 200)
        self.processar()
        self.assertIn("trabalho em andamento", self.win.statusBar().currentMessage())

    def test_muitos_pins_errados_bloqueiam(self):
        errado = "000000" if self.cc.pin != "000000" else "111111"
        for _ in range(cc.MAX_ERROS):
            self.cc.conferir_pin(errado)
        self.assertFalse(self.cc.conferir_pin(self.cc.pin))


if __name__ == "__main__":
    unittest.main()
