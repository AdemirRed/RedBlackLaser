"""Campos do texto variável sem planilha: + Campo e valor editado na tabela mudam o texto na mesa."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QPointF, QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from redblack import texto as tx  # noqa: E402
from redblack.ui.main_window import MainWindow  # noqa: E402

app = QApplication.instance() or QApplication([])


class CamposTest(unittest.TestCase):
    def test_campo_editado_muda_o_desenho(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        w = MainWindow(QSettings(os.path.join(tmp.name, "t.ini"), QSettings.IniFormat))
        w.show_error = lambda *a: None
        w.create_text(tx.TextoParams("Oi {Cliente}", "Arial", 8, variavel=True), QPointF(50, 50))
        caminho = lambda: next(s.snapshot()[0] for s in w.canvas.view.shapes() if isinstance(s.extra, tx.TextoParams))
        escrito = lambda t: tx.build_path(tx.TextoParams(t, "Arial", 8))
        self.assertNotEqual(caminho(), escrito("Oi Fran"))
        self.assertTrue(w.novo_campo("Cliente"))
        self.assertFalse(w.novo_campo("cliente"))                      # repetido
        self.assertFalse(w.novo_campo("n"))                            # reservado
        w.vars_panel.tabela.item(0, 0).setText("Fran")                 # como se digitasse na tabela
        self.assertEqual(caminho(), escrito("Oi Fran"))
        self.assertEqual(w.vars.linhas, (("Fran",),))


if __name__ == "__main__":
    unittest.main()
