"""Impressora térmica de bobina 58 mm: escolha da fila do Windows (fica lembrada) e abertura no papel certo."""
from PySide6.QtGui import QPageSize
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo
from PySide6.QtWidgets import QComboBox

CHAVE = "termica/fila"


def seletor(settings):
    """Lista das impressoras; já vem na última usada ou, na primeira vez, na que tem "58" no nome."""
    combo = QComboBox()
    nomes = QPrinterInfo.availablePrinterNames()
    combo.addItems(nomes)
    combo.setCurrentText(settings.value(CHAVE, "") or next((n for n in nomes if "58" in n), ""))
    combo.textActivated.connect(lambda nome: settings.setValue(CHAVE, nome))
    return combo


def abrir(fila, documento):
    """QPrinter pronto na bobina de 58 mm; ValueError com o motivo se a impressora não servir."""
    info = QPrinterInfo.printerInfo(fila)
    if info.isNull():
        raise ValueError(f"Impressora “{fila}” indisponível. Confira o cabo USB e o driver.")
    impressora = QPrinter(info, QPrinter.HighResolution)
    papeis = [p for p in info.supportedPageSizes() if 57 <= p.size(QPageSize.Millimeter).width() <= 59]
    if not papeis or not impressora.setPageSize(min(papeis, key=lambda p: p.size(QPageSize.Millimeter).height())):
        raise ValueError(f"“{fila}” não aceita bobina de 58 mm. Escolha a impressora térmica.")
    impressora.setDocName(documento)
    return impressora


def conferir_fim(impressora, terminou):
    if not terminou or impressora.printerState() in (QPrinter.Error, QPrinter.Aborted):
        raise ValueError("Falha no envio. Confira a fila antes de tentar novamente.")
