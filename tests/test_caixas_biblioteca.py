"""Gerador de caixas (encaixe de dedos) e arquivos baixados pela Biblioteca de modelos."""
import os
import sys
import tempfile
import unittest
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from redblack.plugins.biblioteca import arquivos as arq  # noqa: E402
from redblack.plugins.caixas import geometria as gm  # noqa: E402
from redblack.plugins.caixas import janela as jc  # noqa: E402
from redblack.ui.main_window import MainWindow  # noqa: E402

app = QApplication.instance() or QApplication([])


class CaixaTest(unittest.TestCase):
    def test_pecas_fecham_sem_folga_nem_sobra(self):
        for c in (gm.Caixa(100, 60, 80, 3, 10, 0, True), gm.Caixa(150, 45, 70, 6, 15, 0, False),
                  gm.Caixa(33, 33, 33, 3, 6, 0, True)):
            vol = sum(gm.area(gm.painel(c, f)) for f in c.faces()) * c.espessura
            t = c.espessura
            dentro = (c.largura - 2 * t) * (c.profundidade - 2 * t) * (c.altura - (2 if c.tampa else 1) * t)
            self.assertAlmostEqual(vol, c.largura * c.profundidade * c.altura - dentro, places=2)

    def test_dedos_impares_e_erros(self):
        self.assertEqual(gm.n_dedos(100, 10), 9)
        self.assertEqual(gm.n_dedos(20, 10), 3)
        self.assertTrue(gm.Caixa(dedo=4, espessura=3).erros())
        self.assertTrue(gm.Caixa(largura=5).erros())
        self.assertFalse(gm.Caixa().erros())

    def test_inserir_na_pagina_com_texto(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        w = MainWindow(QSettings(os.path.join(tmp.name, "t.ini"), QSettings.IniFormat))
        antes = len(w.canvas.view.shapes())
        c = gm.Caixa()
        jc.inserir_caixa(w, c, {"Frente": jc.texto_na_face(c, "Frente", "Fran", "Arial", 12)})
        novos = w.canvas.view.shapes()[antes:] if antes else w.canvas.view.shapes()
        self.assertEqual(len(w.canvas.view.shapes()) - antes, 6)          # um grupo por peça
        self.assertEqual(w.layer("C02").modo, "preenchimento")
        self.assertTrue(novos)

    def test_janela_abre_e_mostra(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        w = MainWindow(QSettings(os.path.join(tmp.name, "t.ini"), QSettings.IniFormat))
        d = jc.JanelaCaixas(w, w)
        d.txt["Frente"].setText("Oi")
        d.vista.grab()                                                    # desenha a prévia 3D sem erro
        self.assertTrue(d.inserir())


class ZipTest(unittest.TestCase):
    def test_zip_extrai_so_importaveis_sem_sair_da_pasta(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        z = os.path.join(tmp.name, "m.zip")
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("../../fora.svg", "<svg/>")
            f.writestr("pasta/peca.dxf", "0\nEOF\n")
            f.writestr("modelo.stl", "solid")
            f.writestr("leia.exe", "MZ")
        destino = os.path.join(tmp.name, "out")
        os.makedirs(destino)
        saidas = arq.extrair_zip(z, destino)
        self.assertEqual(sorted(os.path.basename(p) for p in saidas), ["fora.svg", "peca.dxf"])
        self.assertTrue(all(os.path.dirname(p) == destino for p in saidas))
        self.assertEqual(os.path.basename(arq.nome_livre(destino, "peca.dxf")), "peca (2).dxf")


if __name__ == "__main__":
    unittest.main()
