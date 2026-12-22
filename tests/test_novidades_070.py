"""0.70: picote, importar HPGL/PLT, recortar imagem, cortar só o selecionado e clique que não move a peça."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainterPath  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from redblack import gcode as gc, hpgl, importar_imagem as imgimp, objetos as ob, percurso as pc  # noqa: E402
from redblack.ui.main_window import MainWindow  # noqa: E402

app = QApplication.instance() or QApplication([])


def ret(x, y, w, h, camada="C01"):
    p = QPainterPath()
    p.addRect(QRectF(x, y, w, h))
    return ob.Shape(p, "r", camada, "#fff")


class PicoteTest(unittest.TestCase):
    def test_tracos_e_saltos(self):
        self.assertEqual(pc.com_perfuracao([(0, 0), (10, 0)], 3, 1),
                         [[(0, 0), (3, 0)], [(4, 0), (7, 0)], [(8, 0), (10, 0)]])

    def test_o_traco_dobra_a_esquina(self):
        tr = pc.com_perfuracao([(0, 0), (2, 0), (2, 10)], 3, 1)
        self.assertEqual(tr[0], [(0, 0), (2, 0), (2, 1)])
        self.assertAlmostEqual(tr[1][0][1], 2)

    def test_desligado_devolve_a_linha(self):
        pts = [(0, 0), (10, 0)]
        self.assertEqual(pc.com_perfuracao(pts, 3, 0), [pts])

    def test_miudo_demais_e_recusado(self):
        with self.assertRaises(pc.LimiteExcedido):
            pc.com_perfuracao([(0, 0), (1e7, 0)], 0.1, 0.1)


class HpglTest(unittest.TestCase):
    def ler(self, texto):
        with tempfile.TemporaryDirectory() as d:
            arq = os.path.join(d, "a.plt")
            with open(arq, "wb") as f:
                f.write(texto.encode("latin-1"))
            return hpgl.load(arq, 300)

    def test_medidas_em_mm_com_y_para_cima(self):
        res = self.ler("IN;SP1;PU400,400;PD1200,400,1200,800;PU;")
        (_, p), = res.objetos
        r = p.boundingRect()
        self.assertEqual((r.left(), r.top(), r.width(), r.height()), (10, 280, 20, 10))

    def test_relativo_circulo_e_texto_que_nao_vira_comando(self):
        res = self.ler("IN;PA0,0;LBPD999,999\x03PU40,40;PR;PD40,0;PU;PA200,200;CI80;")
        self.assertEqual(len(res.objetos), 2)
        self.assertAlmostEqual(res.objetos[0][1].boundingRect().width(), 1)
        self.assertAlmostEqual(res.objetos[1][1].boundingRect().width(), 4, places=6)

    def test_recusa_o_que_nao_sabe_ler(self):
        for t in ("isto não é um desenho 123", "IN;PU0,0;PE<=abPDcd;"):
            with self.assertRaises(hpgl.HpglInvalido):
                self.ler(t)


class JanelaTest(unittest.TestCase):
    def setUp(self):
        self.win = MainWindow()
        self.win.resize(1400, 800)
        self.win.show()
        self.view = self.win.canvas.view
        for s in list(self.view.shapes()):
            self.view.scene().removeItem(s)
        app.processEvents()

    def tearDown(self):
        self.win._dirty = False
        self.win.hide()
        self.win.deleteLater()

    def por(self, *itens):
        for i in itens:
            self.view.scene().addItem(i)
        return itens

    def test_so_o_selecionado_vai_para_a_maquina(self):
        a, b = self.por(ret(10, 10, 20, 20), ret(200, 100, 50, 30))
        b.setSelected(True)
        todos = self.win.caixa_do_trabalho()
        self.win.chk_so_selecao.setChecked(True)
        x0, y0, x1, y1 = self.win.caixa_do_trabalho()
        self.assertAlmostEqual(x1 - x0, 50, delta=0.01)
        self.assertGreater(todos[2] - todos[0], 200)
        _, (x0, _, x1, _), _ = self.win.gcode_do_trabalho()
        self.assertAlmostEqual(x1 - x0, 50, delta=0.5)
        b.setSelected(False)
        with self.assertRaises(gc.GcodeInvalido):  # nada selecionado: não pode cortar tudo
            self.win.gcode_do_trabalho()

    def test_recortar_imagem_pela_forma(self):
        q = QImage(100, 100, QImage.Format_RGB32)
        q.fill(QColor("black"))
        from PySide6.QtCore import QBuffer, QIODevice
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        q.save(buf, "PNG")
        im = imgimp.from_bytes(bytes(buf.data()), "x.png").imagem
        img = ob.ImageShape(im, 50, 50, "foto", "C01", "#fff")
        img.setPos(100, 100)
        p = QPainterPath()
        p.addEllipse(QRectF(110, 110, 20, 20))
        molde = ob.Shape(p, "molde", "C01", "#fff")
        self.por(img, molde)
        img.setSelected(True)
        self.assertFalse(self.win.recortar_imagem())  # sem molde
        molde.setSelected(True)
        self.assertTrue(self.win.recortar_imagem())
        nova, = [s for s in self.view.shapes() if isinstance(s, ob.ImageShape)]
        r = nova.sceneTransform().mapRect(nova.path().boundingRect())
        for v, esperado in zip((r.left(), r.top(), r.width(), r.height()), (110, 110, 20, 20)):
            self.assertAlmostEqual(v, esperado, delta=0.01)
        qi = nova.extra.qimage
        self.assertEqual(qi.pixelColor(0, 0).alpha(), 0)  # canto fora do círculo
        self.assertEqual(qi.pixelColor(20, 20).alpha(), 255)
        self.win.undo_stack.undo()
        volta, = [s for s in self.view.shapes() if isinstance(s, ob.ImageShape)]
        self.assertAlmostEqual(volta.path().boundingRect().width(), 50)

    def test_clique_nao_move_mesmo_se_a_area_encolher(self):
        s, = self.por(ret(40, 40, 60, 30))
        vp = self.view.viewport()
        p = QPointF(self.view.mapFromScene(QPointF(70, 55)))

        def mouse(tipo, botoes):
            QApplication.sendEvent(vp, QMouseEvent(tipo, p, vp.mapToGlobal(p), Qt.LeftButton, botoes, Qt.NoModifier))
        mouse(QEvent.MouseButtonPress, Qt.LeftButton)
        self.win.resize(1300, 800)
        app.processEvents()
        mouse(QEvent.MouseButtonRelease, Qt.NoButton)
        self.assertTrue(s.isSelected())
        self.assertEqual((s.sceneTransform().dx(), s.sceneTransform().dy()), (0, 0))


if __name__ == "__main__":
    unittest.main()
