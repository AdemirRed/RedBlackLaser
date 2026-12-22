"""Janela do gerador de caixas: medidas, textos por face, prévia 3D (gira com o mouse) e inserir na página."""
import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QTransform
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDoubleSpinBox, QFontComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QSlider, QVBoxLayout, QWidget,
)

from ... import camadas as cm
from ... import objetos as ob
from ... import texto as tx
from . import geometria as gm

CAM_CORTE, CAM_TEXTO = "C01", "C02"
FACES_TEXTO = ("Frente", "Trás", "Esquerda", "Direita", "Tampa")


def texto_na_face(c: gm.Caixa, face, texto, fonte, altura) -> QPainterPath:
    """Texto centrado na face (encolhe se não couber entre as bordas com dedos)."""
    if not texto.strip():
        return QPainterPath()
    p = tx.build_path(tx.TextoParams(texto, fonte, altura))
    w, h, _ = c.medidas(face)
    b = p.boundingRect()
    if b.isEmpty():
        return QPainterPath()
    livre_w, livre_h = w - 2 * c.espessura - 4, h - 2 * c.espessura - 4
    s = min(1.0, livre_w / b.width(), livre_h / b.height())
    return (QTransform().translate(w / 2, h / 2).scale(s, s).translate(-b.center().x(), -b.center().y())).map(p)


class Vista3D(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(420, 360)
        self.setAccessibleName("Prévia 3D da caixa (arraste para girar)")
        self.yaw, self.pitch, self.explodir = -35.0, 25.0, 0.0
        self.caixa, self.textos = gm.Caixa(), {}
        self._ult = None

    def definir(self, caixa, textos, explodir):
        self.caixa, self.textos, self.explodir = caixa, textos, explodir
        self.update()

    def mousePressEvent(self, e):
        self._ult = e.position()

    def mouseMoveEvent(self, e):
        if self._ult is not None:
            d = e.position() - self._ult
            self.yaw += d.x() * 0.5
            self.pitch = max(-89.0, min(89.0, self.pitch + d.y() * 0.5))
            self._ult = e.position()
            self.update()

    def mouseReleaseEvent(self, e):
        self._ult = None

    def _proj(self, p):
        x, y, z = p
        th, ph = math.radians(self.yaw), math.radians(self.pitch)
        x1, y1 = x * math.cos(th) - y * math.sin(th), x * math.sin(th) + y * math.cos(th)
        return x1, -(z * math.cos(ph) + y1 * math.sin(ph)), y1 * math.cos(ph) - z * math.sin(ph)  # sx, sy, fundo

    def paintEvent(self, _):
        pt = QPainter(self)
        pt.setRenderHint(QPainter.Antialiasing)
        pt.fillRect(self.rect(), QColor("#2b2d31"))
        c = self.caixa
        if c.erros():
            pt.setPen(QColor("#ff8a80"))
            pt.drawText(self.rect(), Qt.AlignCenter, "Medidas inválidas:\n" + "\n".join(c.erros()))
            return
        W, D, H, T = c.largura, c.profundidade, c.altura, c.espessura
        cx, cy, _ = self._proj((W / 2, D / 2, H / 2))
        esc = min(self.width(), self.height()) * 0.55 / (max(W, D, H) + 2 * self.explodir + 1)
        faces = []
        for face in c.faces():
            o, u, v, n = gm.eixos(c, face)
            fora = [o[i] - n[i] * self.explodir for i in range(3)]
            caminho = gm.painel(c, face)
            txt = self.textos.get(face, QPainterPath())
            for camada, prof in ((0, T), (1, 0.0)):  # 0 = face de dentro, 1 = face de fora
                org = [fora[i] + n[i] * prof for i in range(3)]
                ox, oy, oz = self._proj(org)
                ux, uy, _ = self._proj(tuple(org[i] + u[i] for i in range(3)))
                vx, vy, _ = self._proj(tuple(org[i] + v[i] for i in range(3)))
                tf = QTransform((ux - ox) * esc, (uy - oy) * esc, (vx - ox) * esc, (vy - oy) * esc,
                                (ox - cx) * esc + self.width() / 2, (oy - cy) * esc + self.height() / 2)
                centro = [org[i] + (u[i] * c.medidas(face)[0] + v[i] * c.medidas(face)[1]) / 2 for i in range(3)]
                faces.append((self._proj(centro)[2], camada, tf, caminho, txt if camada else None))
        for _, camada, tf, caminho, txt in sorted(faces, key=lambda f: -f[0]):
            pt.setPen(QPen(QColor("#5a3d1e"), 1))
            pt.setBrush(QColor("#d9b07a") if camada else QColor("#b8905c"))
            pt.drawPath(tf.map(caminho))
            if txt is not None and not txt.isEmpty():
                pt.setPen(Qt.NoPen)
                pt.setBrush(QColor("#4a2a12"))
                pt.drawPath(tf.map(txt))
        pt.setPen(QColor("#c9ccd1"))
        pt.drawText(8, self.height() - 8, "Arraste para girar")


class JanelaCaixas(QDialog):
    def __init__(self, parent, janela):
        super().__init__(parent)
        self.janela = janela
        self.setWindowTitle("Gerador de caixas")
        lay = QHBoxLayout(self)
        form = QFormLayout()
        lay.addLayout(form)

        def num(v, mn, mx, dec=1, suf=" mm"):
            s = QDoubleSpinBox()
            s.setRange(mn, mx)
            s.setDecimals(dec)
            s.setValue(v)
            s.setSuffix(suf)
            s.valueChanged.connect(self.atualizar)
            return s
        self.w, self.h, self.d = num(100, 10, 2000), num(60, 10, 2000), num(80, 10, 2000)
        self.t = num(3.0, 0.5, 20, 2)
        self.dedo = num(10, 1, 200)
        self.aj = num(0.1, 0, 5, 2)
        form.addRow(QLabel("<b>Medidas externas</b>"))
        form.addRow("Largura", self.w)
        form.addRow("Altura", self.h)
        form.addRow("Profundidade", self.d)
        form.addRow("Espessura do material", self.t)
        form.addRow("Largura do dedo", self.dedo)
        self.aj.setToolTip("Quanto cada dedo fica mais largo para compensar a queima (0,1–0,2 = justo)")
        form.addRow("Ajuste do encaixe (kerf)", self.aj)
        self.tampa = QCheckBox("Com tampa")
        self.tampa.setChecked(True)
        self.tampa.toggled.connect(self.atualizar)
        form.addRow(self.tampa)
        form.addRow(QLabel("<b>Textos gravados (opcional)</b>"))
        self.txt = {}
        for f in FACES_TEXTO:
            e = QLineEdit()
            e.setPlaceholderText(f"Texto na {f.lower()}")
            e.textChanged.connect(self.atualizar)
            self.txt[f] = e
            form.addRow(f, e)
        self.fonte = QFontComboBox()
        self.fonte.currentFontChanged.connect(self.atualizar)
        form.addRow("Fonte", self.fonte)
        self.alt_txt = num(12, 2, 300)
        form.addRow("Altura do texto", self.alt_txt)
        self.explodir = QSlider(Qt.Horizontal)
        self.explodir.setRange(0, 60)
        self.explodir.setAccessibleName("Separar as peças na prévia")
        self.explodir.valueChanged.connect(self.atualizar)
        form.addRow("Separar peças (prévia)", self.explodir)
        self.aviso = QLabel()
        self.aviso.setWordWrap(True)
        form.addRow(self.aviso)
        inserir = QPushButton("Inserir na página")
        inserir.setDefault(True)
        inserir.clicked.connect(self.inserir)
        form.addRow(inserir)
        dir_ = QVBoxLayout()
        self.vista = Vista3D()
        dir_.addWidget(self.vista, 1)
        lay.addLayout(dir_, 1)
        self.resize(980, 620)
        self.atualizar()

    def caixa(self):
        return gm.Caixa(self.w.value(), self.h.value(), self.d.value(), self.t.value(), self.dedo.value(),
                        self.aj.value(), self.tampa.isChecked())

    def textos(self, c):
        fonte = self.fonte.currentFont().family()
        return {f: texto_na_face(c, f, e.text(), fonte, self.alt_txt.value())
                for f, e in self.txt.items() if f in c.faces()}

    def atualizar(self, *_):
        c = self.caixa()
        e = c.erros()
        self.aviso.setText("⚠ " + "; ".join(e) if e else
                           f"{len(c.faces())} peças. Corte em {CAM_CORTE}, textos em {CAM_TEXTO} (preenchimento).")
        self.vista.definir(c, {} if e else self.textos(c), self.explodir.value())

    def inserir(self):
        c = self.caixa()
        if c.erros():
            self.janela.show_error("Gerador de caixas", "; ".join(c.erros()).capitalize() + ".")
            return False
        inserir_caixa(self.janela, c, self.textos(c))
        return True


def inserir_caixa(janela, c: gm.Caixa, textos: dict):
    """Põe as peças lado a lado na página atual (um grupo por peça: corte + texto), num passo desfazível."""
    from ... import geometria as g
    x, y, linha_h, gap = 10.0, 10.0, 0.0, 5.0
    grupos = []
    for face in c.faces():
        w, h, _ = c.medidas(face)
        if x + w > g.BED_W - 5 and x > 10:
            x, y, linha_h = 10.0, y + linha_h + gap, 0.0
        tf = QTransform.fromTranslate(x, y)
        itens = [ob.Shape(tf.map(gm.painel(c, face)), f"Caixa {face}", CAM_CORTE, cm.cor(CAM_CORTE))]
        t = textos.get(face)
        if t is not None and not t.isEmpty():
            itens.append(ob.Shape(tf.map(t), f"Texto {face}", CAM_TEXTO, cm.cor(CAM_TEXTO)))
        grupos.append(itens)
        x += w + gap
        linha_h = max(linha_h, h)

    def do():
        for lid in (CAM_CORTE, CAM_TEXTO):
            if janela.layer(lid) is None:
                janela.layers.append(cm.nova(lid))
        ct = janela.layer(CAM_TEXTO)
        if any(len(gr) > 1 for gr in grupos) and ct.modo == "linha":
            janela.layers[janela.layers.index(ct)] = cm.alterar(ct, modo="preenchimento")
        janela._por_na_cena(grupos, True)

    janela._edit(f"Caixa {c.largura:g}×{c.altura:g}×{c.profundidade:g}", do)
    janela._refresh_layers()
    janela.statusBar().showMessage(f"Caixa inserida: {len(grupos)} peças (medidas externas).")
