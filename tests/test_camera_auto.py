"""Calibração automática: acha as 4 cruzes numa foto sintética em perspectiva, com luz desigual e um objeto na mesa."""
import random

import pytest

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

from redblack import geometria as g
from redblack.ui.camera import achar_marcas, caminho_marcas, marcas_mm, transformacao

W, H, MW, MH = 1280, 720, 400.0, 410.0


@pytest.fixture(autouse=True)
def _mesa():
    antes = g.BED_W, g.BED_H, g.ORIGEM
    g.definir_mesa(MW, MH)
    yield
    g.definir_mesa(*antes)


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


def test_cruzes_falsas_na_bancada_nao_enganam():
    """Coisas em forma de cruz em volta da mesa (parafusos, quadros, fios) e câmera girada 90°."""
    base, t = _foto()
    esperado = [t.map(QPointF(*m)) for m in marcas_mm(MW, MH)]
    esperado = [(e.x() / W, e.y() / H) for e in esperado]
    for semente in range(3):
        r, img = random.Random(semente), base.copy()
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        for _ in range(14):
            x, y = r.choice([(r.randrange(10, 140), r.randrange(10, 700)), (r.randrange(1150, 1270), r.randrange(10, 700)),
                             (r.randrange(10, 1270), r.randrange(8, 45))])
            s = r.randrange(8, 45)
            p.fillRect(QRectF(x - s, y - s, 2 * s, 2 * s), QColor("#8a8a8a"))
            p.setPen(QPen(QColor("#151515"), 2))
            p.drawLine(QPointF(x - s * .7, y), QPointF(x + s * .7, y))
            p.drawLine(QPointF(x, y - s * .7), QPointF(x, y + s * .7))
        p.end()
        girada = img.transformed(QTransform().rotate(90))
        for foto, certo, antes in ((img, esperado, None),
                                   (girada, [(1 - y, x) for x, y in esperado], [(1 - y, x) for x, y in esperado])):
            pts = achar_marcas(foto, antes)
            assert pts is not None
            for (x, y), (cx, cy) in zip(pts, certo):
                assert abs(x - cx) * foto.width() < 5 and abs(y - cy) * foto.height() < 5


def test_sem_marcas_nao_inventa():
    img = QImage(W, H, QImage.Format_RGB32)
    img.fill(QColor("#d9b98a"))
    assert achar_marcas(img) is None
