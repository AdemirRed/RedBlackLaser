"""BR Code Pix estático para os recibos térmicos."""
import re
import unicodedata
from binascii import crc_hqx

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter

from ..qrcode_rb import matriz


# Vazio de propósito: o repositório é público. Os dados ficam nas configurações deste PC ("Configurar Pix…").
CAMPOS = ("chave", "banco", "titular", "cidade", "uf")


def _campo(tag, valor):
    return f"{tag}{len(valor):02d}{valor}"


def _nome(valor, limite):
    texto = unicodedata.normalize("NFKD", valor)
    texto = "".join(c for c in texto if not unicodedata.combining(c)).upper()
    if not re.fullmatch(r"[A-Z0-9 .'-]+", texto) or not 1 <= len(texto) <= limite:
        raise ValueError("Confira o titular (até 25 caracteres) e a cidade (até 15 caracteres).")
    return texto


def codigo(dados, total):
    chave = dados["chave"]
    if not re.fullmatch(r"(?:[^@\s]+@[^@\s]+\.[^@\s]+|\d{11}|\d{14}|\+[1-9]\d{7,14}|[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})", chave
                        ) or not chave.isascii() or len(chave) > 77:
        raise ValueError("Informe uma chave Pix válida. Use CPF/CNPJ sem pontuação ou telefone com +55 e DDD.")
    if not dados["banco"] or not re.fullmatch("[A-Z]{2}", dados["uf"]):
        raise ValueError("Informe o banco e a sigla da UF.")
    valor = f"{total:.2f}"
    if total <= 0 or len(valor) > 13:
        raise ValueError("O total do recibo excede os limites do QR Pix.")
    conta = _campo("00", "br.gov.bcb.pix") + _campo("01", chave)
    payload = ("000201" + _campo("26", conta) + "520400005303986" + _campo("54", valor) + "5802BR"
               + _campo("59", _nome(dados["titular"], 25)) + _campo("60", _nome(dados["cidade"], 15))
               + _campo("62", _campo("05", "***")) + "6304")
    return payload + f"{crc_hqx(payload.encode('ascii'), 0xFFFF):04X}"


def imagem(carga, largura):
    grade = matriz(carga)
    passo = int(largura) // (len(grade) + 8)
    if passo < 1:
        raise ValueError("Área de impressão insuficiente para o QR Pix.")
    lado = (len(grade) + 8) * passo
    img = QImage(lado, lado, QImage.Format_RGB32)
    img.fill(Qt.white)
    pintor = QPainter(img)
    for y, linha in enumerate(grade):
        for x, escuro in enumerate(linha):
            if escuro:
                pintor.fillRect((x + 4) * passo, (y + 4) * passo, passo, passo, Qt.black)
    pintor.end()
    return img
