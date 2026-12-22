"""Câmera para posicionar (calibração de 4 cantos) e ajustes da camada numa janela (duplo clique)."""
import json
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
        self.w.ask_save = lambda: "discard"  # sem diálogo modal ao fechar nos testes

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

    def test_ver_webcam_de_outro_pc_pela_rede(self):
        import urllib.error
        import urllib.request
        from PySide6.QtCore import QBuffer, QElapsedTimer
        srv = camera.Compartilhar(0)  # porta livre qualquer
        try:
            img = QImage(40, 30, QImage.Format_RGB32)
            img.fill(0xFF3366)
            buf = QBuffer()
            buf.open(QBuffer.WriteOnly)
            img.save(buf, "JPG")
            srv.jpeg = bytes(buf.data())
            with self.assertRaises(urllib.error.HTTPError):  # só a foto, nada mais
                urllib.request.urlopen(f"http://127.0.0.1:{srv.porta}/", timeout=3)
            d = camera.DialogoCamera(self.w, self.w.settings, self.w.canvas.view)
            d.combo.setCurrentIndex(d.combo.findData(camera.REDE))
            d.endereco.setText(f"127.0.0.1:{srv.porta}/camera.jpg")  # endereço completo, como o do celular
            d.show()  # abrir liga a câmera escolhida
            relogio = QElapsedTimer()
            relogio.start()
            while d.imagem.quadro.isNull() and relogio.elapsed() < 5000:
                app.processEvents()
            self.assertEqual((d.imagem.quadro.width(), d.imagem.quadro.height()), (40, 30))
            d.close()
            self.assertFalse(d.timer_rede.isActive())
        finally:
            srv.parar()

    def test_botao_tira_a_grade(self):
        self.w.act_mostrar_grade.setChecked(False)
        self.assertFalse(self.w.canvas.view.mostrar_grade)
        self.assertFalse(self.w.settings.value("mostrar_grade", True, type=bool))
        self.w.canvas.view.grab()
        self.w.act_mostrar_grade.setChecked(True)
        self.assertTrue(self.w.canvas.view.mostrar_grade)

    def test_arrastar_canto_zoom_e_fundo_ao_vivo(self):
        from PySide6.QtCore import QEvent, QPoint, Qt
        from PySide6.QtGui import QMouseEvent, QWheelEvent
        d = camera.DialogoCamera(self.w, self.w.settings, self.w.canvas.view)
        im = d.imagem
        im.resize(480, 300)
        im.quadro = QImage(400, 300, QImage.Format_RGB32)
        d._calibrar()
        for p in [(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)]:
            d._clique(p)

        def rato(tipo, x, y, botao=Qt.LeftButton):
            app.sendEvent(im, QMouseEvent(tipo, QPointF(x, y), QPointF(x, y), botao,
                                          Qt.NoButton if tipo == QEvent.MouseButtonRelease else botao, Qt.NoModifier))
        c1 = im._tela()[0]  # em cima do canto 1; arrasta 20 x 15 px (imagem de 400 x 300 px na tela)
        rato(QEvent.MouseButtonPress, c1.x(), c1.y())
        rato(QEvent.MouseMove, c1.x() + 20, c1.y() + 15)
        rato(QEvent.MouseButtonRelease, c1.x() + 20, c1.y() + 15)
        self.assertAlmostEqual(im.pontos[0][0], 0.15, 6)
        self.assertAlmostEqual(json.loads(self.w.settings.value("camera/pontos"))[0][1], 0.15, 6)  # salvo

        antes = im._norm(QPointF(100, 80))
        app.sendEvent(im, QWheelEvent(QPointF(100, 80), QPointF(100, 80), QPoint(), QPoint(0, 120), Qt.NoButton,
                                      Qt.NoModifier, Qt.NoScrollPhase, False))
        self.assertGreater(im.zoom, 1)
        for a, b in zip(antes, im._norm(QPointF(100, 80))):
            self.assertAlmostEqual(a, b, 6)  # o ponto sob o mouse não sai do lugar

        d.ao_vivo.setChecked(True)
        d.usar_como_fundo()
        novo = QImage(400, 300, QImage.Format_RGB32)
        d._ultimo_fundo = 0
        d._novo_quadro(novo)
        self.assertIs(self.w.canvas.view.fundo_camera[0], novo)  # o fundo acompanha a câmera
        d.tirar_fundo()
        self.assertIsNone(self.w.canvas.view.fundo_camera)

    def test_marcas_de_teste_e_calibrar_por_elas(self):
        from redblack import geometria as g
        d = camera.DialogoCamera(self.w, self.w.settings, self.w.canvas.view)
        antes = len(self.w.canvas.view.shapes())
        d.criar_marcas()
        marca = [s for s in self.w.canvas.view.shapes() if s.name == "Marcas da câmera"]
        self.assertEqual((len(self.w.canvas.view.shapes()), len(marca)), (antes + 1, 1))
        c = self.w.layer(marca[0].layer)
        self.assertEqual((c.nome, c.modo, c.passadas), (camera.CAMADA_MARCAS, "linha", 1))
        r = marca[0].sceneTransform().map(marca[0].path()).boundingRect()  # sem a margem de seleção
        self.assertAlmostEqual(r.left(), camera.MARGEM - 9, 3)
        self.assertAlmostEqual(r.bottom(), g.BED_H - camera.MARGEM + 9, 3)
        self.assertEqual(d.por_marcas.currentIndex(), 1)
        cliques = [(0.2, 0.2), (0.8, 0.2), (0.8, 0.8), (0.2, 0.8)]
        t = camera.transformacao(cliques, 100, 100, 365, 370, marcas=True)
        for (x, y), (mx, my) in zip(cliques, camera.marcas_mm(365, 370)):
            q = t.map(QPointF(x * 100, y * 100))
            self.assertAlmostEqual(q.x(), mx, 3)
            self.assertAlmostEqual(q.y(), my, 3)
        d.close()

    def test_endereco_de_pc_ou_celular(self):
        u = camera.url_da_camera
        self.assertEqual(u("WIN-5O6OED1OA8S"), "http://WIN-5O6OED1OA8S:8765/camera.jpg")
        self.assertEqual(u("192.168.0.9:9000"), "http://192.168.0.9:9000/camera.jpg")
        self.assertEqual(u(" 192.168.0.50:8080/shot.jpg "), "http://192.168.0.50:8080/shot.jpg")  # IP Webcam
        self.assertEqual(u("http://cel:8080/shot.jpg"), "http://cel:8080/shot.jpg")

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
