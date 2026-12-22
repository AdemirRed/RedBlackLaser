"""Calibração automática: acha as 4 cruzes numa foto sintética em perspectiva, com luz desigual e um objeto na mesa."""
import random

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QPolygonF,
    QTransform,
)

from redblack.ui.camera import achar_marcas, caminho_marcas, marcas_mm, transformacao

W, H, MW, MH = 1280, 720, 400.0, 410.0


def _foto():
    # mesa (mm) -> imagem: um trapézio, como câmera inclinada
    quad = [(260, 60), (1010, 90), (1120, 690), (170, 660)]
    t = QTransform()
    assert QTransform.quadToQuad(QPolygonF([QPointF(0, 0), QPointF(MW, 0), QPointF(MW, MH), QPointF(0, MH)]),
                                 QPolygonF([QPointF(*p) for p in quad]), t)
    img = QImage(W, H, QImage.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.fillRect(img.rect(), QColor("#3a3a3a"))
    p.setTransform(t)
    grad = QLinearGradient(0, 0, MW, MH)
    grad.setColorAt(0, QColor("#e6c896"))
    grad.setColorAt(1, QColor("#a8885a"))  # luz desigual
    p.fillRect(QRectF(0, 0, MW, MH), grad)
    pen = QPen(QColor("#3b2a18"), 0.8)
    p.setPen(pen)
    p.drawPath(caminho_marcas(MW, MH))
    p.fillRect(QRectF(150, 120, 60, 25), QColor("#202020"))  # objeto esquecido na mesa
    p.end()
    rnd = random.Random(1)
    for _ in range(4000):  # ruído
        x, y = rnd.randrange(W), rnd.randrange(H)
        img.setPixelColor(x, y, QColor(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)))
    return img, t


def test_acha_as_quatro_cruzes():
    img, t = _foto()
    pts = achar_marcas(img)
    assert pts is not None
    esperado = [t.map(QPointF(*m)) for m in marcas_mm(MW, MH)]
    for (x, y), e in zip(pts, esperado):
        assert abs(x * W - e.x()) < 6 and abs(y * H - e.y()) < 6, (x * W, y * H, e)
    # e a calibração resultante leva cada cruz para o lugar certo na mesa (erro < 2 mm)
    tf = transformacao(pts, W, H, MW, MH, marcas=True)
    for e, m in zip(esperado, marcas_mm(MW, MH)):
        r = tf.map(e)
        assert abs(r.x() - m[0]) < 2 and abs(r.y() - m[1]) < 2


def test_sem_marcas_nao_inventa():
    img = QImage(W, H, QImage.Format_RGB32)
    img.fill(QColor("#d9b98a"))
    assert achar_marcas(img) is None
