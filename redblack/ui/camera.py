"""Câmera (webcam) para posicionar: a foto da mesa vira o fundo da área de desenho.

Calibrar: clicar na imagem os 4 cantos da área de trabalho, na ordem em que aparecem na tela do RedBlack
(1 cima-esquerda, 2 cima-direita, 3 baixo-direita, 4 baixo-esquerda). A imagem é endireitada por perspectiva
(QTransform.quadToQuad) para mm da mesa. Os cliques ficam salvos em 0..1 da imagem (não dependem da resolução).
shortcut: sem correção da distorção da lente (olho de peixe); se as bordas ficarem tortas, adicionar
calibração de lente com um tabuleiro de xadrez.
"""
import json

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF, QTransform
from PySide6.QtMultimedia import QCamera, QMediaCaptureSession, QMediaDevices, QVideoSink
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

from .. import geometria as g

ORDEM = ("cima-esquerda", "cima-direita", "baixo-direita", "baixo-esquerda")


def transformacao(pontos, larg_px, alt_px, mesa_w, mesa_h):
    """4 cliques (x, y em 0..1 da imagem) -> QTransform de pixel da imagem para mm da mesa (Y para baixo)."""
    if len(pontos) != 4:
        return None
    img = QPolygonF([QPointF(x * larg_px, y * alt_px) for x, y in pontos])
    mesa = QPolygonF([QPointF(0, 0), QPointF(mesa_w, 0), QPointF(mesa_w, mesa_h), QPointF(0, mesa_h)])
    t = QTransform()
    return t if QTransform.quadToQuad(img, mesa, t) else None


class _Imagem(QWidget):
    """Mostra o quadro ao vivo e devolve os cliques em 0..1 da imagem."""

    def __init__(self, ao_clicar):
        super().__init__()
        self.quadro, self.pontos, self.ao_clicar = QImage(), [], ao_clicar
        self.setMinimumSize(480, 300)
        self.setAccessibleName("Imagem da câmera")

    def _alvo(self):
        if self.quadro.isNull():
            return QRectF()
        s = min(self.width() / self.quadro.width(), self.height() / self.quadro.height())
        w, h = self.quadro.width() * s, self.quadro.height() * s
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#15171a"))
        r = self._alvo()
        if r.isEmpty():
            p.setPen(QColor("#ccc"))
            p.drawText(self.rect(), Qt.AlignCenter, "Sem imagem (escolha a câmera)")
            return
        p.drawImage(r, self.quadro)
        p.setPen(QPen(QColor("#ffcc33"), 2))
        tela = [QPointF(r.left() + x * r.width(), r.top() + y * r.height()) for x, y in self.pontos]
        for i, q in enumerate(tela):
            p.drawEllipse(q, 6, 6)
            p.drawText(q + QPointF(9, -9), str(i + 1))
        if len(tela) == 4:
            p.drawPolygon(QPolygonF(tela))

    def mousePressEvent(self, e):
        r = self._alvo()
        if e.button() == Qt.LeftButton and r.contains(e.position()):
            self.ao_clicar(((e.position().x() - r.left()) / r.width(), (e.position().y() - r.top()) / r.height()))


class DialogoCamera(QDialog):
    def __init__(self, parent, settings, view):
        super().__init__(parent)
        self.settings, self.view, self.camera = settings, view, None
        self.setWindowTitle("Câmera (webcam) para posicionar")
        self.sessao, self.sink = QMediaCaptureSession(self), QVideoSink(self)
        self.sessao.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._quadro)
        self.calibrando = False

        self.combo = QComboBox()
        self.combo.setAccessibleName("Câmera")
        self.imagem = _Imagem(self._clique)
        try:
            self.imagem.pontos = [tuple(p) for p in json.loads(settings.value("camera/pontos", "[]"))][:4]
        except (ValueError, TypeError):
            self.imagem.pontos = []
        self.aviso = QLabel()
        self.aviso.setWordWrap(True)
        b_cal = QPushButton("1. Calibrar (clicar os 4 cantos)")
        b_cal.clicked.connect(self._calibrar)
        b_usar = QPushButton("2. Usar como fundo do desenho")
        b_usar.setDefault(True)
        b_usar.clicked.connect(self.usar_como_fundo)
        b_tirar = QPushButton("Tirar fundo")
        b_tirar.clicked.connect(lambda: self._por_fundo(None))
        lay = QVBoxLayout(self)
        lay.addWidget(self.combo)
        lay.addWidget(self.imagem, 1)
        lay.addWidget(self.aviso)
        h = QHBoxLayout()
        for b in (b_cal, b_usar, b_tirar):
            h.addWidget(b)
        lay.addLayout(h)
        self.resize(760, 600)

        salvo = settings.value("camera/dispositivo", "")
        for d in QMediaDevices.videoInputs():
            self.combo.addItem(d.description(), d)
            if bytes(d.id()).decode(errors="ignore") == salvo:
                self.combo.setCurrentIndex(self.combo.count() - 1)
        self.combo.currentIndexChanged.connect(lambda _: self._ligar())
        self._texto()

    def showEvent(self, e):
        super().showEvent(e)
        self._ligar()

    def closeEvent(self, e):
        if self.camera is not None:
            self.camera.stop()  # libera a webcam para outros programas
        super().closeEvent(e)

    def _ligar(self):
        if self.camera is not None:
            self.camera.stop()
            self.camera.deleteLater()
            self.camera = None
        d = self.combo.currentData()
        if d is None:
            self.aviso.setText("Nenhuma câmera encontrada. Ligue a webcam no USB e abra esta janela de novo.")
            return
        self.settings.setValue("camera/dispositivo", bytes(d.id()).decode(errors="ignore"))
        self.camera = QCamera(d, self)
        self.sessao.setCamera(self.camera)
        self.camera.start()

    def _quadro(self, frame):
        img = frame.toImage()
        if not img.isNull():
            self.imagem.quadro = img
            self.imagem.update()

    def _texto(self):
        n = len(self.imagem.pontos)
        if self.calibrando and n < 4:
            self.aviso.setText(f"Clique no canto {n + 1} da mesa: {ORDEM[n]} (como aparece na tela do RedBlack).")
        elif n == 4:
            self.aviso.setText("Calibrada. Coloque a peça na mesa e clique em \"Usar como fundo do desenho\".")
        else:
            self.aviso.setText("Primeiro calibre: clique em Calibrar e depois nos 4 cantos da mesa na imagem.")

    def _calibrar(self):
        self.calibrando, self.imagem.pontos = True, []
        self.imagem.update()
        self._texto()

    def _clique(self, pt):
        if not self.calibrando:
            return
        self.imagem.pontos.append(pt)
        if len(self.imagem.pontos) == 4:
            self.calibrando = False
            self.settings.setValue("camera/pontos", json.dumps(self.imagem.pontos))
        self.imagem.update()
        self._texto()

    def usar_como_fundo(self):
        q = self.imagem.quadro
        t = None if q.isNull() else transformacao(self.imagem.pontos, q.width(), q.height(), g.BED_W, g.BED_H)
        if t is None:
            QMessageBox.information(self, "Câmera", "Precisa da imagem da câmera e da calibração (4 cantos).")
            return
        self._por_fundo((q.copy(), t))

    def _por_fundo(self, fundo):
        self.view.fundo_camera = fundo
        self.view.resetCachedContent()
        self.view.viewport().update()
