"""Fontes extras: as que vêm com o programa e as que o usuário acrescenta (sem instalar no Windows)."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtGui import QFontDatabase  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from redblack import texto as tx  # noqa: E402

app = QApplication.instance() or QApplication([])
FONTE_WINDOWS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "georgia.ttf")


class FontesTest(unittest.TestCase):
    def tearDown(self):
        # Registrar fontes no QApplication é global e muda a fonte substituta das famílias ausentes (ex.: "Arial"
        # no modo headless), o que quebraria os testes de texto que rodam depois. Desfaz ao terminar.
        QFontDatabase.removeAllApplicationFonts()

    @unittest.skipUnless(os.path.exists(FONTE_WINDOWS), "sem fonte de exemplo")
    def test_adicionar_copia_registra_e_recusa_o_que_nao_e_fonte(self):
        with tempfile.TemporaryDirectory() as tmp:
            falso = os.path.join(tmp, "falso.ttf")
            with open(falso, "w") as f:
                f.write("não sou fonte")
            destino = os.path.join(tmp, "fontes")
            familias, ruins = tx.adicionar_fontes([FONTE_WINDOWS, falso], destino)
            self.assertIn("Georgia", familias)
            self.assertEqual(ruins, ["falso.ttf"])
            self.assertEqual(os.listdir(destino), ["georgia.ttf"])  # o falso não fica na pasta
            self.assertIn("Georgia", tx.carregar_fontes([destino]))
            self.assertTrue(tx.font_available("Georgia"))

    def test_fontes_que_vem_com_o_programa_carregam(self):
        nomes = [n for n in os.listdir(tx.PASTA_FONTES) if n.lower().endswith(tx.EXT_FONTE)] \
            if os.path.isdir(tx.PASTA_FONTES) else []
        familias = tx.carregar_fontes([tx.PASTA_FONTES])
        self.assertEqual(bool(nomes), bool(familias))
        for f in familias:
            self.assertTrue(tx.font_available(f))


if __name__ == "__main__":
    unittest.main()
