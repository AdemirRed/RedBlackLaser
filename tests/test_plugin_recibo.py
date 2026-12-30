import os
import sys
import tempfile
import unittest
from binascii import crc_hqx
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from redblack.plugins import etiquetas as et, pix, recibo, termica  # noqa: E402

APP = QApplication.instance() or QApplication([])
DADOS = {"chave": "loja@example.com", "banco": "Banco", "titular": "José da Silva", "cidade": "São Paulo", "uf": "SP"}


class PixTest(unittest.TestCase):
    def test_codigo_leva_chave_valor_e_crc(self):
        carga = pix.codigo(DADOS, Decimal("19.99"))
        self.assertIn("0116loja@example.com", carga)
        self.assertIn("540519.99", carga)
        self.assertIn("5913JOSE DA SILVA6009SAO PAULO", carga)
        self.assertEqual(carga[-4:], f"{crc_hqx(carga[:-4].encode(), 0xFFFF):04X}")
        # exemplo oficial do manual do Banco Central
        oficial = ("00020126580014br.gov.bcb.pix0136123e4567-e12b-12d1-a456-4266554400005204000053039865802BR"
                   "5913Fulano de Tal6008BRASILIA62070503***6304")
        self.assertEqual(f"{crc_hqx(oficial.encode(), 0xFFFF):04X}", "1D3D")

    def test_nenhum_dado_pessoal_no_codigo(self):
        self.assertFalse(hasattr(pix, "PADRAO"))


class JanelasTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.pai = QWidget()
        self.pai.settings = QSettings(str(Path(self.tmp.name) / "c.ini"), QSettings.IniFormat)
        p = mock.patch.object(termica.QPrinterInfo, "availablePrinterNames", return_value=["PDF", "POS-58"])
        p.start()
        self.addCleanup(p.stop)

    def _emitir(self, forma, qr=True, pix_ok=True):
        for k, v in DADOS.items() if pix_ok else ():
            self.pai.settings.setValue(f"recibo_pix/{k}", v)
        d = recibo.Recibo(self.pai)
        d.descricao.setText("Chaveiro")
        d.quantidade.setValue(3)
        d.preco.setValue(19.99)
        d.adicionar()
        d.pagamento.setCurrentText(forma)
        d.qr.setChecked(qr)
        with mock.patch.object(recibo, "imprimir") as imp, mock.patch.object(recibo, "QMessageBox") as msg:
            d.emitir()
        return imp, msg

    def test_dinheiro_nao_leva_qr_nem_exige_pix(self):
        imp, _ = self._emitir("Dinheiro", pix_ok=False)
        fila, texto, _, carga = imp.call_args.args
        self.assertEqual(fila, "POS-58")
        self.assertIsNone(carga)
        self.assertIn("3 x R$ 19,99 = R$ 59,97", texto)
        self.assertIn("TOTAL RECEBIDO: R$ 59,97", texto)
        self.assertNotIn("Chave Pix", texto)

    def test_pix_a_pagar_leva_qr_e_pix_ja_pago_nao(self):
        _, texto, _, carga = self._emitir("Pix")[0].call_args.args
        self.assertIn("540559.97", carga)
        self.assertIn("TOTAL A PAGAR: R$ 59,97", texto)
        self.assertIsNone(self._emitir("Pix", qr=False)[0].call_args.args[3])

    def test_pix_sem_chave_avisa(self):
        imp, msg = self._emitir("Pix", pix_ok=False)
        imp.assert_not_called()
        self.assertIn("Configurar Pix", msg.warning.call_args.args[2])

    def test_impressora_escolhida_fica_lembrada(self):
        d = et.Etiquetas(self.pai)
        self.assertEqual(d.fila.currentText(), "POS-58")
        d.fila.textActivated.emit("PDF")
        self.assertEqual(termica.seletor(self.pai.settings).currentText(), "PDF")

    def test_etiqueta_invalida_nao_imprime(self):
        d = et.Etiquetas(self.pai)
        self.assertFalse(d.enviar.isEnabled())
        d.produto.setText("Porta-caneta")
        self.assertTrue(d.enviar.isEnabled())
        d.tipo.setCurrentText(et.EAN)
        d.codigo.setText("123")
        self.assertFalse(d.enviar.isEnabled())
        self.assertIn("EAN-13", d.previa.text())


class EtiquetaTest(unittest.TestCase):
    def test_barras_impressas_conferem_com_o_codigo(self):
        img = et.imagem("RedBlack", "Porta-caneta", 25.0, et.EAN, "789123456789", 30)
        bits, _ = et.barras("789123456789")
        y = next(y for y in range(img.height() - 40, 0, -1)
                 if sum(img.pixelColor(x, y).black() > 128 for x in range(img.width())) == bits.count("1") * 3)
        preto = [img.pixelColor(x, y).black() > 128 for x in range(img.width())]
        x0 = preto.index(True)
        self.assertEqual("".join("1" if preto[x0 + i * 3 + 1] else "0" for i in range(95)), bits)

    def test_so_preto_e_branco(self):
        img = et.imagem("RedBlack", "Chaveiro com nome gravado", 12.5, et.QR, "https://example.com", 30)
        cores = {img.pixelColor(x, y).name() for x in range(img.width()) for y in range(img.height())}
        self.assertEqual(cores, {"#000000", "#ffffff"})

    def test_texto_que_nao_cabe_avisa(self):
        with self.assertRaises(ValueError):
            et.imagem("", "palavra " * 80, 0, et.SEM_CODIGO, "", 15)


if __name__ == "__main__":
    unittest.main()
