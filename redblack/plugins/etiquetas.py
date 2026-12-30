"""Etiquetas de produto (loja, nome, preço, código EAN-13 ou QR) para a térmica de 58 mm.

A etiqueta é desenhada uma vez, no tamanho exato dos pontos da impressora (203 dpi): a prévia é a própria imagem
impressa, e as barras saem com largura inteira em pontos (senão o leitor falha).
"""
from PySide6.QtCore import QLocale, QRect, QRectF, Qt
from PySide6.QtGui import QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox,
    QVBoxLayout,
)

from . import termica
from .orcamento import reais
from ..codigo_barras import barras
from ..qrcode_rb import matriz

DPI = 203
LARGURA = 380  # pontos úteis (47,5 mm) da bobina de 58 mm
ESPACO = 16  # pontos entre etiquetas, com a linha de corte no meio
MARGEM = 8
LETRA_MINIMA = 16  # 2 mm: menor que isso a térmica borra
SEM_CODIGO, EAN, QR = "Sem código", "Código de barras (EAN-13)", "QR Code (link ou texto)"


def pontos(mm):
    return round(mm * DPI / 25.4)


def _texto(p, area, texto, maximo, peso=QFont.Bold):
    """Escreve centralizado na maior letra que cabe na área."""
    fonte = QFont("Arial")
    fonte.setWeight(peso)
    fonte.setStyleStrategy(QFont.NoAntialias)  # a térmica só tem preto: cinza vira pontilhado
    for tamanho in range(maximo, LETRA_MINIMA - 1, -1):
        fonte.setPixelSize(tamanho)
        p.setFont(fonte)
        r = p.boundingRect(area, Qt.AlignCenter | Qt.TextWordWrap, texto)
        if r.width() <= area.width() and r.height() <= area.height():
            p.drawText(area, Qt.AlignCenter | Qt.TextWordWrap, texto)
            return
    raise ValueError(f"“{texto}” não cabe na etiqueta. Encurte o texto ou aumente a altura.")


def _linhas(p, area, loja, produto, preco):
    """Loja em cima, nome no meio e preço embaixo; o que estiver vazio cede o lugar."""
    y, fim = area.top(), area.bottom() + 1
    if loja:
        h = max(LETRA_MINIMA + 6, area.height() // 6)
        _texto(p, QRect(area.left(), y, area.width(), h), loja, 24, QFont.DemiBold)
        y += h
    if preco:
        h = (fim - y) * 45 // 100
        _texto(p, QRect(area.left(), fim - h, area.width(), h), reais(preco), 72)
        fim -= h
    _texto(p, QRect(area.left(), y, area.width(), fim - y), produto, 44)


def imagem(loja, produto, preco, tipo, codigo, altura_mm):
    """QImage de uma etiqueta em pontos da impressora; ValueError se algo não couber ou o código for inválido."""
    if not produto:
        raise ValueError("Informe o nome do produto.")
    img = QImage(LARGURA, pontos(altura_mm), QImage.Format_RGB32)
    img.fill(Qt.white)
    area = img.rect().adjusted(MARGEM, MARGEM, -MARGEM, -MARGEM)
    p = QPainter(img)
    try:
        p.setPen(Qt.black)
        if tipo == QR:
            if not codigo:
                raise ValueError("Informe o link ou texto do QR Code.")
            grade = matriz(codigo)
            lado = min(area.height(), area.width() // 2)
            passo = lado // (len(grade) + 4)  # 2 módulos brancos por lado, além da margem da etiqueta
            if passo < 3:  # 0,375 mm por módulo: abaixo disso o celular não lê bem na térmica
                raise ValueError("O QR Code ficaria pequeno demais. Encurte o texto ou aumente a altura.")
            x0, y0 = area.left() + 2 * passo, area.top() + (area.height() - passo * len(grade)) // 2
            for y, linha in enumerate(grade):
                for x, escuro in enumerate(linha):
                    if escuro:
                        p.fillRect(x0 + x * passo, y0 + y * passo, passo, passo, Qt.black)
            area.setLeft(area.left() + (len(grade) + 4) * passo)
        elif tipo == EAN:
            bits, numero = barras(codigo)
            passo = LARGURA // (len(bits) + 18)  # 11 módulos brancos à esquerda e 7 à direita
            altura = max(pontos(8), area.height() * 35 // 100)
            y0, x0 = area.bottom() + 1 - altura - 24, (LARGURA - (len(bits) + 18) * passo) // 2 + 11 * passo
            for i, bit in enumerate(bits):
                if bit == "1":
                    p.fillRect(x0 + i * passo, y0, passo, altura, Qt.black)
            _texto(p, QRect(area.left(), y0 + altura, area.width(), 24), numero, 20, QFont.DemiBold)
            area.setBottom(y0 - 5)
        _linhas(p, area, loja, produto, preco)
    finally:
        p.end()
    return img


def imprimir(fila, img, copias):
    impressora = termica.abrir(fila, "Etiquetas RedBlack")
    escala = impressora.resolution() / DPI
    pagina = impressora.pageRect(termica.QPrinter.DevicePixel)
    passo = img.height() + ESPACO
    por_pagina = int((pagina.height() / escala + ESPACO) // passo)
    if por_pagina < 1:
        raise ValueError("A etiqueta é mais alta que o papel da impressora.")
    p = QPainter()
    if not p.begin(impressora):
        raise ValueError(f"Não foi possível iniciar a impressão em “{fila}”.")
    try:
        p.scale(escala, escala)
        for i in range(copias):
            if i and i % por_pagina == 0 and not impressora.newPage():
                impressora.abort()
                raise ValueError("Impressão interrompida. Confira a fila antes de tentar novamente.")
            y = i % por_pagina * passo
            p.drawImage(QRectF(0, y, img.width(), img.height()), img)
            if i + 1 < copias and y + passo + img.height() <= pagina.height() / escala:
                p.setPen(QPen(Qt.black, 1, Qt.DashLine))
                p.drawLine(0, y + img.height() + ESPACO // 2, img.width(), y + img.height() + ESPACO // 2)
    finally:
        terminou = p.end()
    termica.conferir_fim(impressora, terminou)


class Etiquetas(QDialog):
    def __init__(self, janela):
        super().__init__(janela)
        self.setWindowTitle("Etiquetas de produto")
        self.settings = janela.settings
        self.img = None
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        self.loja = QLineEdit(self.settings.value("etiquetas/loja", "RedBlack"))
        self.produto = QLineEdit()
        self.preco = QDoubleSpinBox()
        self.preco.setLocale(QLocale("pt_BR"))
        self.preco.setRange(0, 999999.99)
        self.preco.setPrefix("R$ ")
        self.preco.setSpecialValueText("Sem preço")
        self.tipo = QComboBox()
        self.tipo.addItems([SEM_CODIGO, EAN, QR])
        self.codigo = QLineEdit()
        self.altura = QSpinBox()
        self.altura.setRange(15, 100)
        self.altura.setSuffix(" mm")
        self.altura.setValue(int(self.settings.value("etiquetas/altura", 30)))
        self.copias = QSpinBox()
        self.copias.setRange(1, 200)
        self.fila = termica.seletor(self.settings)
        for nome, campo in [("Loja (opcional)", self.loja), ("Produto", self.produto), ("Preço", self.preco),
                            ("Código", self.tipo), ("Número, link ou texto", self.codigo),
                            ("Altura da etiqueta", self.altura), ("Quantidade", self.copias),
                            ("Impressora", self.fila)]:
            form.addRow(nome, campo)
        self.previa = QLabel(alignment=Qt.AlignCenter)
        self.previa.setMinimumSize(LARGURA + 20, pontos(30) + 20)
        self.previa.setWordWrap(True)
        self.previa.setAccessibleName("Prévia da etiqueta")
        layout.addWidget(self.previa)
        self.enviar = QPushButton("Imprimir etiquetas")
        self.enviar.clicked.connect(self.emitir)
        layout.addWidget(self.enviar)
        for sinal in (self.loja.textChanged, self.produto.textChanged, self.preco.valueChanged,
                      self.tipo.currentTextChanged, self.codigo.textChanged, self.altura.valueChanged):
            sinal.connect(self.atualizar)
        self.atualizar()

    def atualizar(self, *_):
        tipo = self.tipo.currentText()
        self.codigo.setEnabled(tipo != SEM_CODIGO)
        try:
            self.img = imagem(self.loja.text().strip(), self.produto.text().strip(), self.preco.value(), tipo,
                              self.codigo.text().strip(), self.altura.value())
            self.previa.setPixmap(QPixmap.fromImage(self.img))
        except ValueError as erro:
            self.img = None
            self.previa.setText(str(erro))
        self.enviar.setEnabled(self.img is not None and self.fila.count() > 0)

    def emitir(self):
        try:
            imprimir(self.fila.currentText(), self.img, self.copias.value())
        except ValueError as erro:
            QMessageBox.warning(self, "Impressão", str(erro))
            return
        self.settings.setValue("etiquetas/loja", self.loja.text().strip())
        self.settings.setValue("etiquetas/altura", self.altura.value())
        QMessageBox.information(self, "Etiquetas", f"{self.copias.value()} etiqueta(s) enviada(s) para "
                                                   f"{self.fila.currentText()}.")


def registrar(janela, menu):
    def abrir():
        dialogo = Etiquetas(janela)
        dialogo.setAttribute(Qt.WA_DeleteOnClose)
        dialogo.show()
        return dialogo

    menu.addAction("Etiquetas de produto…").triggered.connect(abrir)
