"""Câmera para posicionar (calibração de 4 cantos) e ajustes da camada numa janela (duplo clique)."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QPointF, QSettings, QTimer  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from redblack.ui import camera  # noqa: E402
from redblack.ui.main_window import MainWindow  # noqa: E402

app = QApplication.instance() or QApplication([])


class CameraTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w = MainWindow(QSettings(os.path.join(self.tmp.name, "t.ini"), QSettings.IniFormat))

    def tearDown(self):
        self.w.close()
        self.tmp.cleanup()

    def test_botao_na_barra_de_cima(self):
        self.assertIn(self.w.act_camera, self.w.barra_principal.actions())
        self.assertFalse(self.w.act_camera.icon().isNull())

    def test_cantos_clicados_viram_cantos_da_mesa(self):
        t = camera.transformacao([(0.1, 0.2), (0.9, 0.1), (0.8, 0.9), (0.2, 0.8)], 640, 480, 365, 370)
        for (x, y), (mx, my) in zip([(0.1, 0.2), (0.9, 0.1), (0.8, 0.9), (0.2, 0.8)],
                                    [(0, 0), (365, 0), (365, 370), (0, 370)]):
            q = t.map(QPointF(x * 640, y * 480))
            self.assertAlmostEqual(q.x(), mx, 3)
            self.assertAlmostEqual(q.y(), my, 3)
        self.assertIsNone(camera.transformacao([(0, 0)], 640, 480, 365, 370))

    def test_fundo_da_camera_desenha_e_sai(self):
        d = camera.DialogoCamera(self.w, self.w.settings, self.w.canvas.view)
        d.imagem.quadro = QImage(64, 48, QImage.Format_RGB32)
        d._calibrar()
        for p in [(0, 0), (1, 0), (1, 1), (0, 1)]:
            d._clique(p)
        d.usar_como_fundo()
        self.assertIsNotNone(self.w.canvas.view.fundo_camera)
        self.w.canvas.view.grab()  # pinta o fundo sem erro
        d._por_fundo(None)
        self.assertIsNone(self.w.canvas.view.fundo_camera)
        d.close()

    def test_duplo_clique_abre_ajustes_e_devolve_ao_painel(self):
        if not self.w.layer_table.rowCount():
            self.skipTest("sem camada na tabela")
        aberta = []

        def fechar():
            dlg = QApplication.activeModalWidget()
            aberta.append(isinstance(dlg, QDialog) and self.w.layer_form_box.window() is dlg)
            dlg.accept()
        QTimer.singleShot(0, fechar)
        self.w.layer_table.selectRow(0)
        self.w.ajustes_camada_janela()
        self.assertEqual(aberta, [True])
        self.assertIs(self.w.layer_form_box.window(), self.w)


if __name__ == "__main__":
    unittest.main()
