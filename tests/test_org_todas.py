"""Organizar em todas as chapas (nesting entre páginas, canto inferior esquerdo, agrupa contidos)
e a alça de mover + proteção do redimensionar."""
import math
import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QPointF, QRectF, QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from redblack import formas as fm  # noqa: E402
from redblack import objetos as ob  # noqa: E402
from redblack import geometria as g  # noqa: E402
from redblack.ui.main_window import MainWindow  # noqa: E402

app = QApplication.instance() or QApplication([])


class OrgTodasTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.win = MainWindow(QSettings(os.path.join(self.tmp.name, "t.ini"), QSettings.IniFormat))
        self.win.ask_save = lambda: "discard"
        self.win.new_document()

    def tearDown(self):
        self.win.close()
        self.tmp.cleanup()

    def ret(self, *r):
        self.win.create_shape(fm.rect_path(QRectF(*r)), "rect")
        return self.win._sel()[0]

    def _todos(self):
        todos = list(self.win.canvas.view.shapes())
        for pg in self.win.paginas:
            if pg is not None:
                todos += [ob.from_snapshot(sn) for sn in pg[0]]
        return todos

    def test_minimo_de_chapas_e_nao_perde_pecas(self):
        for _ in range(5):                                  # 5 peças grandes: ~1 por chapa (mesa ~400)
            self.ret(0, 0, 300, 300)
        self.assertTrue(self.win.organizar_todas_chapas({"espaco": 3.0, "margem": 3.0, "girar": True}))
        self.assertEqual(len(self._todos()), 5)             # nenhuma peça some
        self.assertGreaterEqual(len(self.win.paginas), 2)   # precisou de várias chapas

    def test_encosta_canto_inferior_esquerdo(self):
        self.ret(200, 50, 60, 40)                           # peça longe do canto
        self.win.organizar_todas_chapas({"espaco": 2.0, "margem": 2.0, "girar": False})
        b = ob.geom_rect(self.win.canvas.view.shapes()[0])
        self.assertAlmostEqual(b.left(), 2.0, 3)                       # encostada na margem esquerda
        self.assertAlmostEqual(b.bottom(), g.BED_H - 2.0, 3)          # e embaixo (origem da máquina)

    def test_agrupa_quem_tem_coisa_dentro(self):
        self.ret(0, 0, 120, 120)
        self.ret(30, 30, 20, 20)                            # dentro da primeira
        self.win.organizar_todas_chapas({"espaco": 2.0, "margem": 2.0, "girar": False})
        self.assertTrue(any(isinstance(x, ob.GroupShape) for x in self._todos()))

    def test_nao_agrupa_pecas_de_chapas_diferentes(self):
        self.ret(0, 0, 300, 200)                            # chapa 1: peça grande
        self.win.adicionar_pagina()
        self.ret(20, 20, 100, 50)                           # chapa 2: no "meio" da grande, mas é outra chapa
        self.win.organizar_todas_chapas({"espaco": 3.0, "margem": 3.0, "girar": False})
        todos = self._todos()
        self.assertEqual(len(todos), 2)                     # não sumiu nem virou grupo
        self.assertFalse(any(isinstance(x, ob.GroupShape) for x in todos))

    def test_peca_maior_que_chapa_nao_trava_e_vai_para_aba_propria(self):
        self.ret(0, 0, 60, 40)
        self.win.create_shape(fm.rect_path(QRectF(0, 177, g.BED_W, 0.01)), "rect")   # guia da largura da mesa
        self.assertTrue(self.win.organizar_todas_chapas({"espaco": 3.0, "margem": 3.0, "girar": True}))
        self.assertEqual(self.win.nomes_paginas[-1], "Não couberam")
        self.assertEqual(len(self._todos()), 2)                                       # nada some

    def test_organizar_comum_nao_gira_grupo(self):
        a = self.ret(0, 0, 200, 40)
        b = self.ret(200, 0, 163, 40)                       # juntos 363: não cabe deitado (361), caberia girado
        self.win.canvas.scene.clearSelection()
        a.setSelected(True)
        b.setSelected(True)
        self.win.group_selected()
        self.win.dispor_na_mesa({"espaco": 2.0, "margem": 2.0, "girar": True})
        grupo = next(s for s in self.win.canvas.view.shapes() if isinstance(s, ob.GroupShape))
        self.assertAlmostEqual(ob.geom_rect(grupo).width(), 363, 3)   # continua deitado (não girou 90°)

    def test_alca_mover_existe_e_desloca(self):
        s = self.ret(100, 100, 40, 20)
        v = self.win.canvas.view
        app.processEvents()
        self.assertIn("move", [n for n, _ in v.overlay.handle_points()])
        r = ob.bounds([s])
        start = QPointF(r.left(), r.top())
        v._drag = {"kind": "move", "start": start, "rect": r, "originals": [(s, s.sceneTransform())]}
        v._drag_update(QPointF(start.x() + 30, start.y() + 15), False)
        b = ob.geom_rect(s)
        self.assertAlmostEqual(b.left(), 130, 4)
        self.assertAlmostEqual(b.top(), 115, 4)

    def test_redimensionar_lado_zero_nao_estoura(self):
        s = self.ret(100, 100, 40, 20)
        v = self.win.canvas.view
        r = QRectF(100, 100, 0, 20)                          # largura degenerada (lado ~0)
        v._drag = {"kind": "e", "start": QPointF(100, 100), "rect": r, "originals": [(s, s.sceneTransform())]}
        v._drag_update(QPointF(160, 110), False)             # não pode dividir por zero
        self.assertTrue(math.isfinite(ob.geom_rect(s).width()))


if __name__ == "__main__":
    unittest.main()
