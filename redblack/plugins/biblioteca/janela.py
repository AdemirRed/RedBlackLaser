"""Janela da Biblioteca de modelos: lista de sites grátis + navegador (QtWebEngine). Download aceito só para os
tipos que o programa importa; terminou, entra na página aberta."""
import os
import zipfile

from PySide6.QtCore import QStandardPaths, Qt, QUrl
from PySide6.QtWebEngineCore import QWebEngineDownloadRequest, QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSplitter, QVBoxLayout,
)

from . import arquivos as arq

SITES = (
    ("3axis.co — arquivos laser grátis", "https://3axis.co/"),
    ("DXF Downloads — DXF grátis", "https://dxfdownloads.com/"),
    ("SVG Repo — ícones e vetores", "https://www.svgrepo.com/"),
    ("FreeSVG — vetores livres", "https://freesvg.org/"),
    ("Openclipart — domínio público", "https://openclipart.org/"),
    ("Thingiverse — corte a laser", "https://www.thingiverse.com/search?q=laser+cut&type=things"),
    ("Printables — corte a laser", "https://www.printables.com/search/models?q=laser%20cut"),
    ("Boxes.py — gerador de caixas online", "https://boxes.hackerspace-bamberg.de/"),
)


def pasta_downloads() -> str:
    base = QStandardPaths.writableLocation(QStandardPaths.DownloadLocation) or os.path.expanduser("~")
    p = os.path.join(base, "RedBlack Laser")
    os.makedirs(p, exist_ok=True)
    return p


class JanelaBiblioteca(QDialog):
    def __init__(self, parent, janela):
        super().__init__(parent)
        self.janela = janela
        self.setWindowTitle("Biblioteca de modelos")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        dados = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "RedBlack Laser", "navegador")
        self.perfil = QWebEngineProfile("RedBlackBiblioteca", self)
        self.perfil.setPersistentStoragePath(dados)
        self.perfil.setCachePath(os.path.join(dados, "cache"))
        self.perfil.downloadRequested.connect(self._download)

        lay = QVBoxLayout(self)
        barra = QHBoxLayout()
        self.voltar, self.avancar, self.recarregar = QPushButton("◀"), QPushButton("▶"), QPushButton("⟳")
        for b, dica in ((self.voltar, "Voltar"), (self.avancar, "Avançar"), (self.recarregar, "Recarregar")):
            b.setToolTip(dica)
            b.setAccessibleName(dica)
            b.setFixedWidth(36)
            barra.addWidget(b)
        self.endereco = QLineEdit()
        self.endereco.setAccessibleName("Endereço")
        self.endereco.returnPressed.connect(self._ir)
        barra.addWidget(self.endereco, 1)
        abrir_pasta = QPushButton("Pasta dos downloads")
        abrir_pasta.clicked.connect(lambda: os.startfile(pasta_downloads()))
        barra.addWidget(abrir_pasta)
        lay.addLayout(barra)

        div = QSplitter()
        self.lista = QListWidget()
        self.lista.setAccessibleName("Sites grátis")
        for nome, url in SITES:
            it = QListWidgetItem(nome)
            it.setData(Qt.UserRole, url)
            self.lista.addItem(it)
        self.lista.currentItemChanged.connect(lambda it, _: it and self.abrir(it.data(Qt.UserRole)))
        div.addWidget(self.lista)
        self.web = QWebEngineView()
        self.web.setPage(QWebEnginePage(self.perfil, self.web))
        self.web.urlChanged.connect(lambda u: self.endereco.setText(u.toString()))
        self.voltar.clicked.connect(self.web.back)
        self.avancar.clicked.connect(self.web.forward)
        self.recarregar.clicked.connect(self.web.reload)
        div.addWidget(self.web)
        div.setSizes([240, 1000])
        lay.addWidget(div, 1)
        self.status = QLabel("Escolha um site. Baixou SVG, DXF, PDF, imagem ou ZIP: entra direto na página aberta.")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.resize(1250, 800)
        self.lista.setCurrentRow(0)

    def abrir(self, url):
        self.web.setUrl(QUrl(url))

    def _ir(self):
        t = self.endereco.text().strip()
        if t:
            self.abrir(t if "://" in t else "https://" + t)

    def _download(self, item: QWebEngineDownloadRequest):
        nome = item.downloadFileName()
        if arq.extensao(nome) not in arq.ACEITOS:
            item.cancel()
            self.status.setText(f"“{nome}” não foi baixado: o programa importa só "
                                + ", ".join(e[1:].upper() for e in arq.ACEITOS) + ".")
            return
        destino = arq.nome_livre(pasta_downloads(), nome)
        item.setDownloadDirectory(os.path.dirname(destino))
        item.setDownloadFileName(os.path.basename(destino))
        item.isFinishedChanged.connect(lambda: self._terminou(item, destino))
        item.accept()
        self.status.setText(f"Baixando {os.path.basename(destino)}…")

    def _terminou(self, item, caminho):
        if item.state() != QWebEngineDownloadRequest.DownloadCompleted:
            self.status.setText(f"Download de {os.path.basename(caminho)} não terminou ({item.interruptReasonString()}).")
            return
        self.importar(caminho)

    def importar(self, caminho) -> int:
        """Importa o arquivo (ou os importáveis de dentro do ZIP) na página aberta. Devolve quantos entraram."""
        if arq.extensao(caminho) == ".zip":
            pasta = os.path.splitext(caminho)[0]
            os.makedirs(pasta, exist_ok=True)
            try:
                lista = arq.extrair_zip(caminho, pasta)
            except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as e:  # corrompido, senha, inválido
                self.status.setText(f"ZIP não abriu: {e}")
                return 0
            if not lista:
                self.status.setText(f"{os.path.basename(caminho)} não tem arquivos que o programa importa "
                                    "(ex.: só STL de impressora 3D).")
                return 0
        else:
            lista = [caminho]
        ok = sum(bool(self.janela.import_path(p)) for p in lista)
        self.status.setText(f"{ok} arquivo(s) importado(s) na página aberta. Salvos em {pasta_downloads()}")
        return ok
