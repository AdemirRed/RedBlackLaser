"""Recibos de compra para a impressora térmica de 58 mm, com QR Pix quando o cliente ainda vai pagar."""
from datetime import datetime
from decimal import Decimal
from uuid import uuid4

from PySide6.QtCore import QLocale, QRectF, QSizeF, Qt
from PySide6.QtGui import QFont, QPainter, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QMessageBox, QPushButton, QSpinBox, QVBoxLayout,
)

from .orcamento import reais
from . import pix, termica


def texto_recibo(emitente, cliente, pagamento, itens, numero, data, pago=True):
    linhas = [emitente, "RECIBO DE COMPRA", numero, data.strftime("%d/%m/%Y %H:%M")]
    if cliente:
        linhas.append(f"Cliente: {cliente}")
    linhas.append("")
    for descricao, quantidade, preco in itens:
        linhas.extend([descricao, f"{quantidade} x {reais(preco)} = {reais(quantidade * preco)}"])
    total = sum(q * p for _, q, p in itens)
    linhas.extend(["", f"{'TOTAL RECEBIDO' if pago else 'TOTAL A PAGAR'}: {reais(total)}", f"Pagamento: {pagamento}"])
    return "\n".join(linhas)


def imprimir(fila, texto, numero, carga_pix=None):
    impressora = termica.abrir(fila, f"Recibo {numero}")
    doc = QTextDocument()
    doc.documentLayout().setPaintDevice(impressora)
    # A POS-58 oferece cerca de 48 mm úteis na bobina de 58 mm.
    doc.setDefaultFont(QFont("Arial", 10, QFont.DemiBold))
    doc.setPageSize(QSizeF(impressora.pageRect(QPrinter.DevicePixel).size()))
    doc.setPlainText(texto)
    qr = pix.imagem(carga_pix, doc.pageSize().width()) if carga_pix else None
    pintor = QPainter()
    if not pintor.begin(impressora):
        raise ValueError(f"Não foi possível iniciar a impressão em “{fila}”.")
    try:
        pagina = QRectF(0, 0, doc.pageSize().width(), doc.pageSize().height())
        for indice in range(doc.pageCount()):
            if indice and not impressora.newPage():
                impressora.abort()
                raise ValueError("Impressão interrompida. Confira a fila antes de tentar novamente.")
            pintor.save()
            pintor.translate(0, -pagina.top())
            doc.drawContents(pintor, pagina)
            pintor.restore()
            pagina.translate(0, pagina.height())
        if qr is not None:
            altura = doc.pageSize().height()
            y = int(doc.size().height() - (doc.pageCount() - 1) * altura) + 1
            if y + qr.height() > altura:
                if not impressora.newPage():
                    impressora.abort()
                    raise ValueError("Falha ao imprimir o QR Pix. Confira a fila.")
                y = 0
            pintor.drawImage(int((doc.pageSize().width() - qr.width()) / 2), y, qr)
    finally:
        terminou = pintor.end()
    termica.conferir_fim(impressora, terminou)


class Recibo(QDialog):
    def __init__(self, janela):
        super().__init__(janela)
        self.setWindowTitle("Recibo de compra")
        self.itens = []
        self.settings = janela.settings
        layout = QVBoxLayout(self)
        form = QFormLayout()
        layout.addLayout(form)
        self.emitente = QLineEdit(janela.settings.value("recibo/emitente", "RedBlack"))
        self.cliente = QLineEdit()
        self.pagamento = QComboBox()
        self.pagamento.addItems(["Pix", "Dinheiro", "Cartão de débito", "Cartão de crédito", "Transferência"])
        self.qr = QCheckBox("Ainda não pagou: imprimir o QR Code Pix com o valor")
        self.qr.setChecked(True)
        self.pagamento.currentTextChanged.connect(lambda forma: self.qr.setEnabled(forma == "Pix"))
        self.fila = termica.seletor(self.settings)
        self.descricao = QLineEdit()
        self.quantidade = QSpinBox()
        self.quantidade.setRange(1, 99999)
        self.preco = QDoubleSpinBox()
        self.preco.setLocale(QLocale("pt_BR"))
        self.preco.setRange(0, 9999999.99)
        self.preco.setPrefix("R$ ")
        for nome, campo in [("Emitente", self.emitente), ("Cliente (opcional)", self.cliente),
                            ("Pagamento", self.pagamento), ("", self.qr), ("Produto ou serviço", self.descricao),
                            ("Quantidade", self.quantidade), ("Preço unitário", self.preco)]:
            form.addRow(nome, campo)
        botoes = QHBoxLayout()
        layout.addLayout(botoes)
        for nome, acao in [("Adicionar item", self.adicionar), ("Remover selecionado", self.remover)]:
            botao = QPushButton(nome)
            botao.clicked.connect(acao)
            botoes.addWidget(botao)
        self.lista = QListWidget()
        layout.addWidget(self.lista)
        self.total = QLabel()
        layout.addWidget(self.total)
        rodape = QFormLayout()
        rodape.addRow("Impressora (58 mm)", self.fila)
        layout.addLayout(rodape)
        configurar = QPushButton("Configurar Pix…")
        configurar.clicked.connect(self.configurar_pix)
        layout.addWidget(configurar)
        self.enviar = QPushButton("Imprimir recibo")
        self.enviar.clicked.connect(self.emitir)
        layout.addWidget(self.enviar)
        self.atualizar()

    def dados_pix(self):
        return {k: self.settings.value(f"recibo_pix/{k}", "") for k in pix.CAMPOS}

    def configurar_pix(self):
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Configurar Pix do recibo")
        form = QFormLayout(dialogo)
        campos = {}
        dados = self.dados_pix()
        for k, rotulo in [("chave", "Chave Pix"), ("titular", "Titular"), ("banco", "Banco"),
                          ("cidade", "Cidade"), ("uf", "UF")]:
            campos[k] = QLineEdit(dados[k])
            form.addRow(rotulo, campos[k])
        botoes = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        form.addRow(botoes)

        def salvar():
            valores = {k: campo.text().strip() for k, campo in campos.items()}
            valores["uf"] = valores["uf"].upper()
            try:
                pix.codigo(valores, Decimal("1.00"))
            except ValueError as erro:
                QMessageBox.warning(dialogo, "Pix", str(erro))
                return
            for k, v in valores.items():
                self.settings.setValue(f"recibo_pix/{k}", v)
            self.settings.sync()
            dialogo.accept()

        botoes.accepted.connect(salvar)
        botoes.rejected.connect(dialogo.reject)
        dialogo.exec()

    def adicionar(self):
        descricao = self.descricao.text().strip()
        preco = Decimal(str(self.preco.value()))
        if not descricao or preco <= 0:
            QMessageBox.warning(self, "Item", "Informe a descrição e um preço maior que zero.")
            return
        quantidade = self.quantidade.value()
        self.itens.append((descricao, quantidade, preco))
        self.lista.addItem(f"{quantidade} × {descricao} — {reais(preco * quantidade)}")
        self.descricao.clear()
        self.preco.setValue(0)
        self.quantidade.setValue(1)
        self.descricao.setFocus()
        self.atualizar()

    def remover(self):
        linha = self.lista.currentRow()
        if linha >= 0:
            self.lista.takeItem(linha)
            self.itens.pop(linha)
            self.atualizar()

    def atualizar(self):
        self.total.setText("Total: " + reais(sum(q * p for _, q, p in self.itens)))
        self.enviar.setEnabled(bool(self.itens) and self.fila.count() > 0)

    def emitir(self):
        if self.descricao.text().strip() or self.preco.value():
            QMessageBox.warning(self, "Item pendente", "Adicione o item em edição ou limpe os campos.")
            return
        if not self.emitente.text().strip():
            QMessageBox.warning(self, "Emitente", "Informe quem recebeu o pagamento.")
            return
        com_qr = self.qr.isEnabled() and self.qr.isChecked()
        numero = uuid4().hex[:12].upper()
        texto = texto_recibo(self.emitente.text().strip(), self.cliente.text().strip(),
                             self.pagamento.currentText(), self.itens, numero, datetime.now(), not com_qr)
        carga = None
        try:
            if com_qr:
                dados = self.dados_pix()
                if not dados["chave"]:
                    raise ValueError("Informe a sua chave em “Configurar Pix…” ou desmarque o QR Code.")
                carga = pix.codigo(dados, sum(q * p for _, q, p in self.itens))
                texto += (f"\n\nPix · {dados['banco']}\n{dados['titular']}\n{dados['cidade']} - {dados['uf']}"
                          f"\nChave Pix: {dados['chave']}")
            imprimir(self.fila.currentText(), texto, numero, carga)
        except ValueError as erro:
            QMessageBox.warning(self, "Impressão", str(erro))
            return
        self.settings.setValue("recibo/emitente", self.emitente.text().strip())
        QMessageBox.information(self, "Recibo", f"Recibo {numero} enviado para {self.fila.currentText()}.")
        self.accept()


def registrar(janela, menu):
    dialogo = None

    def abrir():
        nonlocal dialogo
        if dialogo is None:
            dialogo = Recibo(janela)
            dialogo.setAttribute(Qt.WA_DeleteOnClose)
            dialogo.destroyed.connect(limpar)
        dialogo.show()
        dialogo.raise_()
        dialogo.activateWindow()

    def limpar():
        nonlocal dialogo
        dialogo = None

    menu.addAction("Recibo de compra…").triggered.connect(abrir)
