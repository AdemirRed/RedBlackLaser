"""Solda/união mantém o que está dentro; ciclo do canto (redondo → 45° → vivo); cisalhar pelas alças do meio."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QEvent, QPointF, QRectF, QSettings, Qt  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from redblack import formas as fm  # noqa: E402
from redblack import nos  # noqa: E402
from redblack import objetos as ob  # noqa: E402
from redblack.ui.main_window import MainWindow  # noqa: E402

app = QApplication.instance() or QApplication([])


def pontos(p):
    return [(round(p.elementAt(i).x, 4), round(p.elementAt(i).y, 4)) for i in range(p.elementCount())]


class CicloDoCantoTest(unittest.TestCase):
    def test_redondo_45_e_vivo(self):
        ret = fm.rect_path(QRectF(0, 0, 100, 40))
        canto = next(c for c in nos.cantos_boleaveis(ret) if c[2] == (100, 0))
        redondo, n = nos.bolear(ret, 8, [canto[:2]])
        self.assertEqual(n, 1)
        arco = nos.cantos_redondos(redondo)
        self.assertEqual(len(arco), 1)
        chanfro = nos.chanfrar(redondo, *arco[0][:2])
        self.assertEqual(nos.cantos_redondos(chanfro), [])
        ch = nos.chanfros(chanfro)
        self.assertEqual(len(ch), 1)
        self.assertEqual(tuple(round(v, 6) for v in ch[0][2]), (96.0, 4.0))  # meio da reta de 45° (recuo de 8 nos dois lados)
        vivo = nos.canto_vivo(chanfro, *ch[0][:2])
        self.assertEqual(sorted(set(pontos(vivo))), sorted(set(pontos(ret))))  # voltou ao retângulo
        self.assertEqual(nos.chanfros(ret), [])  # lados do retângulo não são chanfro


class JanelaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.w = MainWindow(QSettings(os.path.join(self.tmp.name, "t.ini"), QSettings.IniFormat))
        self.w.ask_save = lambda: "discard"
        self.w.show_error = self.w.show_info = lambda *a: None
        self.w.resize(1400, 900)
        self.w.show()
        app.processEvents()
        self.w.new_document()
        self.view = self.w.canvas.view

    def tearDown(self):
        self.w.close()
        self.tmp.cleanup()

    def add(self, nome, path):
        s = ob.Shape(path, nome, "C01", "#2f6bff")
        self.w._edit("t", lambda: self.view.scene().addItem(s))
        return next(x for x in self.view.shapes() if x.name == nome)

    def test_solda_nao_engole_o_que_esta_dentro(self):
        placa = self.add("Placa", fm.rect_path(QRectF(100, 100, 100, 50)))
        pega = self.add("Pega", fm.rect_path(QRectF(190, 110, 40, 30)))  # sobrepõe a borda: junta
        furo = self.add("Furo", fm.ellipse_path(QRectF(120, 115, 20, 20)))  # inteiro dentro: fica
        for s in (placa, pega, furo):
            s.setSelected(True)
        self.assertTrue(self.w.booleana("solda"))
        nomes = sorted(s.name for s in self.view.shapes())
        self.assertEqual(nomes, ["Furo", "Solda"])
        solda = next(s for s in self.view.shapes() if s.name == "Solda")
        r = ob.geom_rect(solda)
        self.assertEqual((r.left(), r.right()), (100, 230))  # placa + pega numa forma só

    def test_solda_macho_e_femea(self):
        # dente 10 mm de largura que passa 5 mm acima da borda de cima da placa e entra 5 mm nela
        placa = self.add("Placa", fm.rect_path(QRectF(100, 100, 100, 50)))
        dente = self.add("Dente", fm.rect_path(QRectF(140, 95, 10, 10)))
        dente.setSelected(True)
        placa.setSelected(True)  # clicado depois: a maior continua sendo a base
        self.assertTrue(self.w.booleana("femea"))
        (s,) = self.view.shapes()
        self.assertEqual(s.name, "Placa")
        caminho = s.sceneTransform().map(s.path())
        self.assertEqual(ob.geom_rect(s).top(), 100)  # nada para fora
        self.assertFalse(caminho.contains(QPointF(145, 102)))  # rasgo aberto
        self.assertTrue(caminho.contains(QPointF(145, 107)))
        self.w.undo_stack.undo()
        for x in self.view.shapes():
            x.setSelected(True)
        self.assertTrue(self.w.booleana("macho"))
        (s,) = self.view.shapes()
        self.assertEqual(ob.geom_rect(s).top(), 95)  # dente para fora
        self.assertTrue(s.sceneTransform().map(s.path()).contains(QPointF(145, 97)))
        self.view.scene().clearSelection()
        self.add("Longe", fm.rect_path(QRectF(0, 0, 10, 10)))
        for x in self.view.shapes():
            x.setSelected(True)
        self.assertFalse(self.w.booleana("femea"))  # não encosta: avisa e não mexe
        self.assertEqual(len(self.view.shapes()), 2)

    def test_ciclo_pelo_clique(self):
        placa = self.add("Placa", fm.rect_path(QRectF(100, 100, 120, 40)))
        self.view.ajustar_a(QRectF(80, 80, 160, 80))
        app.processEvents()
        self.w.tools["bolear"].trigger()
        self.w.raio_bolear.setValue(10)
        self.assertTrue(self.w.bolear_em(QPointF(100.5, 100.5)))  # redondo
        placa = next(s for s in self.view.shapes() if s.name == "Placa")
        meio_arco = nos.cantos_redondos(placa.path())[0][2]
        self.assertTrue(self.w.bolear_em(QPointF(*meio_arco)))  # 45°
        placa = next(s for s in self.view.shapes() if s.name == "Placa")
        self.assertEqual(len(nos.chanfros(placa.path())), 1)
        meio_chanfro = nos.chanfros(placa.path())[0][2]
        self.assertTrue(self.w.bolear_em(QPointF(*meio_chanfro)))  # vivo
        placa = next(s for s in self.view.shapes() if s.name == "Placa")
        self.assertEqual(len(fm.nodes(placa.path())), 4)

    def test_cisalhar_arrastando(self):
        placa = self.add("Placa", fm.rect_path(QRectF(100, 100, 100, 50)))
        self.view.scene().clearSelection()
        placa.setSelected(True)
        self.view.ajustar_a(QRectF(60, 60, 200, 140))
        app.processEvents()
        self.w.interruptores["cisalhar"].setChecked(True)
        alca = dict(self.view.overlay.handle_points())["n"]  # meio de cima
        self.assertEqual(self.view.handle_at(self.view.mapFromScene(alca)), "n")
        vp = self.view.viewport()

        def ev(k, pt, b, bs):
            pos = self.view.mapFromScene(pt)
            app.sendEvent(vp, QMouseEvent(k, QPointF(pos), QPointF(vp.mapToGlobal(pos)), b, bs, Qt.NoModifier))
            app.processEvents()
        ev(QEvent.MouseButtonPress, alca, Qt.LeftButton, Qt.LeftButton)
        ev(QEvent.MouseMove, alca + QPointF(10, 0), Qt.NoButton, Qt.LeftButton)
        ev(QEvent.MouseMove, alca + QPointF(20, 0), Qt.NoButton, Qt.LeftButton)
        ev(QEvent.MouseButtonRelease, alca + QPointF(20, 0), Qt.LeftButton, Qt.NoButton)
        placa = next(s for s in self.view.shapes() if s.name == "Placa")
        topo = placa.sceneTransform().map(QPointF(100, 100))
        base = placa.sceneTransform().map(QPointF(100, 150))
        self.assertAlmostEqual(base.x(), 100, delta=0.6)  # a base fica
        self.assertAlmostEqual(topo.x() - base.x(), 20, delta=1.5)  # o topo andou: tirou do esquadro
        self.assertAlmostEqual(ob.geom_rect(placa).height(), 50, delta=1e-6)  # altura não mudou
        self.w.interruptores["cisalhar"].setChecked(False)


class DicasAnimadasTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = MainWindow(QSettings(os.path.join(tmp.name, "t.ini"), QSettings.IniFormat))
        self.w.ask_save = lambda: "discard"
        self.w.resize(1920, 1040)
        self.w.show()
        QApplication.processEvents()

    def tearDown(self):
        self.w.close()
        QApplication.processEvents()

    def _folhas(self, m):
        for a in m.actions():
            if a.menu():
                yield from self._folhas(a.menu())
            elif not a.isSeparator():
                yield a

    def test_todas_as_cenas_desenham(self):
        from PySide6.QtCore import QRect
        from redblack.ui.animacoes import JOG, TABELA
        d = self.w.dicas.dica
        for cena in {c for c, _ in TABELA.values()} | set(JOG.values()):
            for t in (0.0, 0.33, 0.66, 0.999):
                d.mostrar("Nome", "Texto bem comprido para quebrar em mais de uma linha.", cena, QRect(0, 0, 20, 20))
                d.t = t
                d.grab()
        d.esconder()

    def test_toda_funcao_tem_animacao_e_explicacao(self):
        """Comando novo sem animação reprova aqui: acrescente-o à TABELA de animacoes.py."""
        from PySide6.QtWidgets import QAbstractButton, QToolButton
        from redblack.ui.animacoes import buscar, nome_limpo
        from redblack.ui.dica_animada import Dicas
        falta = []
        acoes = list(self._folhas(self.w.menuBar()))
        acoes += [a for a in self.w._menu_contexto if a is not None and not a.menu()]
        for a in acoes:
            cena, frase = buscar(a.text(), a.toolTip())
            if not cena or not frase or frase == nome_limpo(a.text()):
                falta.append(a.text())
        falta += [t for k, t in self.w.ACOES_CAMADAS if k and not buscar(t)[0]]
        for b in self.w.findChildren(QAbstractButton):
            interno = b.objectName().startswith("qt_") or b.objectName().startswith("Scroll")
            if interno or (isinstance(b, QToolButton) and b.menu()):  # botão de grupo: os itens têm a deles
                continue
            nome, cena, frase = Dicas.cena_de(b)
            if not cena or not nome or not frase or frase == nome:
                falta.append(b.text() or b.toolTip())
        for campo in self.w.layer_form.values():
            if not all(Dicas.cena_de(campo)[1:]):
                falta.append(campo.property("dica"))
        self.assertEqual(falta, [])

    def test_aparece_no_botao_e_no_menu_sem_cobrir_e_some(self):
        from PySide6.QtCore import QEvent, QRect
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QToolBar
        d = self.w.dicas
        botao = self.w.barra_principal.widgetForAction(self.w.actions_by_key["undo"])
        QApplication.sendEvent(botao, QEvent(QEvent.Enter))
        self.assertTrue(d.espera.isActive())
        d._mostrar()
        self.assertTrue(d.dica.isVisible())
        self.assertEqual(d.dica.titulo, "Desfazer")
        barra = next(b for b in self.w.findChildren(QToolBar) if b.isAncestorOf(botao))
        self.assertFalse(d.dica.geometry().intersects(QRect(barra.mapToGlobal(barra.rect().topLeft()), barra.size())))
        QApplication.sendEvent(botao, QEvent(QEvent.Leave))
        self.assertFalse(d.dica.isVisible())
        menu = self.w.menuBar().actions()[1].menu()
        menu.popup(self.w.mapToGlobal(self.w.rect().center()))
        desfazer = self.w.actions_by_key["undo"]
        self.assertFalse(desfazer.isEnabled())  # item cinza também explica para que serve
        QTest.mouseMove(menu, menu.actionGeometry(desfazer).center())
        self.assertTrue(d.espera.isActive())
        d._mostrar()
        self.assertTrue(d.dica.isVisible())
        self.assertFalse(d.dica.geometry().intersects(menu.geometry()))
        menu.close()
        d.dica._passo()
        self.assertFalse(d.dica.isVisible())
        self.w.settings.setValue("dicas_animadas", False)  # Configurações → Visual
        QApplication.sendEvent(botao, QEvent(QEvent.Enter))
        self.assertFalse(d.espera.isActive())

    def test_botoes_agrupados_abrem_na_tela_grande_e_fecham_na_pequena(self):
        def soltos(largura, altura):
            self.w.resize(largura, altura)
            for _ in range(5):
                QApplication.processEvents()
            return [titulo for barra, titulo, agrupado, _ in self.w._grupos_vista
                    if barra is self.w.barra_principal and not agrupado.isVisible()]
        todos = soltos(1920, 1040)
        self.assertIn("Espelhar", todos)
        self.assertTrue(all(self.w.barra_principal.widgetForAction(a).isVisible() for a in self.w.acts_girar))
        self.assertLess(len(soltos(900, 700)), len(todos))
        self.assertEqual(soltos(1920, 1040), todos)


if __name__ == "__main__":
    unittest.main()
