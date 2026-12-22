"""Sobrecorte e preencher todas as formas de uma vez."""
import math
import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import Qt, QRectF  # noqa: E402
from PySide6.QtGui import QTransform  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from redblack import camadas as cm  # noqa: E402
from redblack import formas as fm  # noqa: E402
from redblack import frisos as fr  # noqa: E402
from redblack import gcode as gc  # noqa: E402
from redblack import percurso as pc  # noqa: E402

app = QApplication.instance() or QApplication([])


def snap(path):
    return (path, QTransform(), "x", "C01", "#fff", None)


class ExtrasTest(unittest.TestCase):
    def test_sobrecorte(self):
        c = cm.alterar(cm.nova("C01"), sobrecorte_mm=3)
        p = pc.gerar([snap(fm.rect_path(QRectF(10, 10, 20, 20)))], [c])
        self.assertAlmostEqual(p.comprimento_corte, 80 + 3, 6)
        corte = [t for t in p.trechos if t.tipo == "corte"][0]
        self.assertAlmostEqual(pc._dist(corte.pontos[-1], corte.pontos[0]), 3, 6)   # passou 3 mm do início
        self.assertEqual(pc.com_sobrecorte([(0, 0), (5, 0)], 3), [(0, 0), (5, 0)])   # aberto: igual

    def test_preencher_juntas_mesmo_corte_menos_ida(self):
        f = fr.Frisos(60.09, 50, 19, 0.3, 0, 20, 20)
        snaps = [snap(sp) for sp in fm.subcaminhos(f.frisos())]              # 19 frisos separados
        base = cm.alterar(cm.nova("C01"), modo="preenchimento", intervalo_mm=0.1)
        sep = pc.gerar(snaps, [base])
        jun = pc.gerar(snaps, [cm.alterar(base, preencher_juntas=True)])
        self.assertAlmostEqual(jun.comprimento_corte, sep.comprimento_corte, 3)
        self.assertNotEqual(len(jun.trechos), 0)
        self.assertTrue(gc.analisar(gc.gerar(jun, [cm.alterar(base, preencher_juntas=True)]))["dentro_da_area"])

    def test_formas_separadas_sem_atravessar_o_vao(self):
        """Duas letras no mesmo objeto: uma de cada vez; o furo fica com a letra dele; nada grava duas vezes."""
        dois = fm.rect_path(QRectF(0, 0, 10, 10)) + fm.rect_path(QRectF(100, 0, 10, 10))
        dois.addPath(fm.rect_path(QRectF(3, 3, 4, 4)))  # furo da primeira
        polys = [[(p.x(), p.y()) for p in sp] for sp in dois.toSubpathPolygons()]
        g = pc.ilhas(polys)
        self.assertEqual(sorted(len(x) for x in g), [1, 2])
        c = cm.alterar(cm.nova("C01"), modo="preenchimento", intervalo_mm=0.5, flood_fill=False)
        p = pc.gerar([snap(dois)], [c])
        def pulos_longos(pp):
            return sum(1 for t in pp.trechos if t.tipo == "vazio" and pc._dist(t.pontos[0], t.pontos[-1]) > 50)
        jun = pc.gerar([snap(dois)], [cm.alterar(c, preencher_juntas=True)])
        self.assertAlmostEqual(p.comprimento_corte, jun.comprimento_corte, 6)
        self.assertLessEqual(pulos_longos(p), 3)  # ir, trocar de letra uma vez, voltar
        self.assertGreater(pulos_longos(jun), 10)  # juntas: atravessa o vão a cada linha
        sob = [[(0, 0), (10, 0), (10, 10), (0, 10)], [(5, 5), (15, 5), (15, 15), (5, 15)]]
        self.assertEqual(len(pc.ilhas(sob)), 1)  # sobrepostas: juntas (não grava a sobra duas vezes)

    def test_flood_fill_grava_cada_perna_do_u_inteira(self):
        """Flood Fill (LightBurn): no U, uma perna inteira, depois a outra; mesma área gravada; ida e volta."""
        u = [[(0, 0), (10, 0), (10, 30), (30, 30), (30, 0), (40, 0), (40, 40), (0, 40), (0, 0)]]
        normal = pc.hachura(u, 1.0, True, 0.0, True, flood=False)
        flood = pc.hachura(u, 1.0, True, 0.0, True, flood=True)
        comp = lambda ls: sum(abs(b[0] - a[0]) for a, b in ls)
        self.assertAlmostEqual(comp(normal), comp(flood), 6)
        def pulos_no_vao(ls):  # vai de uma perna (x<=10) para a outra (x>=30) entre duas linhas seguidas
            return sum(1 for l1, l2 in zip(ls, ls[1:]) if (l1[1][0] <= 10) != (l2[0][0] <= 10)
                       and l1[1][1] < 30 and l2[0][1] < 30)
        self.assertGreater(pulos_no_vao(normal), 20)
        self.assertLessEqual(pulos_no_vao(flood), 1)
        perna = [ln for ln in flood if ln[0][1] < 30 and ln[0][0] <= 10]
        self.assertNotEqual(perna[0][0][0] < perna[0][1][0], perna[1][0][0] < perna[1][1][0])  # ida e volta
        rodou = pc.hachura(u, 1.0, True, 90.0, True, flood=True)  # outro ângulo: mesma área
        self.assertAlmostEqual(sum(math.dist(a, b) for a, b in rodou), comp(normal), 3)

    def test_flood_fill_casos_da_revisao(self):
        """Achados da revisão do Codex: forma fina não some; só num sentido = sempre da esquerda; muitas regiões
        de cima para baixo."""
        dois = fm.rect_path(QRectF(0, 0, 10, 2)) + fm.rect_path(QRectF(20, 3, 4, 0.2))
        c = cm.alterar(cm.nova("C01"), modo="preenchimento", intervalo_mm=1.0)
        com, sem = pc.gerar([snap(dois)], [c]), pc.gerar([snap(dois)], [cm.alterar(c, flood_fill=False)])
        self.assertAlmostEqual(com.comprimento_corte, 24, 6)
        self.assertAlmostEqual(com.comprimento_corte, sem.comprimento_corte, 6)
        uni = pc._flood([(0.5, [(0, 10)]), (2.5, [(2, 9)])], 1.0, False)
        self.assertTrue(all(a[0] < b[0] for a, b in uni))
        n = pc.MAX_REGIOES_ORDEM + 1
        muitas = pc._flood([(y, [(x * 3, x * 3 + 1) for x in range(n)]) for y in (0.5, 5.5)], 1.0, True)
        ys = [a[1] for a, _ in muitas]
        self.assertEqual(ys, sorted(ys))  # tudo de cima, depois tudo de baixo

    def test_contorno_dentro_de_outro_e_furo_como_no_lightburn(self):
        """Moldura: o quadrado de dentro é furo mesmo desenhado no mesmo sentido, ou sendo outro objeto da camada.
        Contornos que só se cruzam (letra cursiva) continuam somando."""
        from PySide6.QtGui import QPainterPath, QPolygonF
        from PySide6.QtCore import QPointF

        def quadrado(x, y, lado):
            return QPolygonF([QPointF(x, y), QPointF(x + lado, y), QPointF(x + lado, y + lado), QPointF(x, y + lado)])
        c = cm.alterar(cm.nova("C01"), modo="preenchimento", intervalo_mm=1.0)
        mesmo = QPainterPath()
        mesmo.addPolygon(quadrado(0, 0, 50))
        mesmo.closeSubpath()
        mesmo.addPolygon(quadrado(5, 5, 40))  # mesmo sentido do de fora
        mesmo.closeSubpath()
        mesmo.setFillRule(Qt.WindingFill)
        self.assertAlmostEqual(pc.gerar([snap(mesmo)], [c]).comprimento_corte, 900, 3)
        fora, dentro = fm.rect_path(QRectF(0, 0, 50, 50)), fm.rect_path(QRectF(5, 5, 40, 40))
        self.assertAlmostEqual(pc.gerar([snap(fora), snap(dentro)], [c]).comprimento_corte, 900, 3)
        cruz = QPainterPath()
        cruz.addPolygon(QPolygonF([QPointF(0, 10), QPointF(30, 10), QPointF(30, 20), QPointF(0, 20)]))
        cruz.closeSubpath()
        cruz.addPolygon(QPolygonF([QPointF(10, 0), QPointF(20, 0), QPointF(20, 30), QPointF(10, 30)]))
        cruz.closeSubpath()
        cruz.setFillRule(Qt.WindingFill)
        self.assertAlmostEqual(pc.gerar([snap(cruz)], [c]).comprimento_corte, 500, 3)  # 300 + 300 − 100 do meio

    def test_flood_fill_na_camada_e_no_projeto(self):
        c = cm.nova("C01")
        self.assertTrue(c.flood_fill)  # padrão ligado, como o arquivo que grava bem no LightBurn
        self.assertEqual(cm.validar(cm.alterar(c, flood_fill=False)), [])
        u = fm.rect_path(QRectF(0, 0, 10, 30)) + fm.rect_path(QRectF(30, 0, 10, 30))
        base = cm.alterar(c, modo="preenchimento", intervalo_mm=0.5)
        com = pc.gerar([snap(u)], [base])
        sem = pc.gerar([snap(u)], [cm.alterar(base, flood_fill=False)])
        self.assertAlmostEqual(com.comprimento_corte, sem.comprimento_corte, 6)


if __name__ == "__main__":
    unittest.main()
