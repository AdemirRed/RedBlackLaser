"""Animações das dicas: uma cena curta por função (menus, barras, camadas e máquina), desenhada pelo programa.

TABELA liga o nome do comando (sem "&" e "…") à cena e a uma frase. Sem frase, vale a dica que o comando já tem."""
import math
import re

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainterPath, QPen, QPolygonF, QTransform

from .. import formas_prontas as fp
from .dica_animada import AMARELO, AZUL, CINZA, DEMOS, VERMELHO, _caneta, _cursor, _fase

BRANCO, VERDE, ROSA, FUNDO = QColor("#ffffff"), QColor("#2fd36b"), QColor("#ff2bd6"), QColor("#2a2d33")
MADEIRA, ESCURO, QUEIMADO = QColor("#c99a5b"), QColor("#1d2026"), QColor("#4a2f16")
P = QPointF


# ---------- peças de desenho ----------
def _txt(p, r, s, cor=AMARELO, tam=9, alinha=Qt.AlignCenter):
    p.setPen(cor)
    p.setFont(QFont("Segoe UI", tam, QFont.Bold))
    p.drawText(r, alinha, s)


def _leg(p, W, H, s):
    _txt(p, QRectF(0, H - 20, W, 18), s)


def _cheio(p, cor):
    p.setPen(Qt.NoPen)
    p.setBrush(cor)


def _vazio(p, cor=AZUL, larg=2.0, tracejado=False):
    p.setPen(_caneta(cor, larg, tracejado))
    p.setBrush(Qt.NoBrush)


def _sel(p, r):
    _vazio(p, ROSA, 1.5, True)
    p.drawRect(r.adjusted(-4, -4, 4, 4))


def _cx(c, w, h):
    return QRectF(c.x() - w / 2, c.y() - h / 2, w, h)


def _mix(a, b, f):
    return a + (b - a) * f


def _pt(a, b, f):
    return P(_mix(a.x(), b.x(), f), _mix(a.y(), b.y(), f))


def _ret(r):
    q = QPainterPath()
    q.addRect(r)
    return q


def _elip(r):
    q = QPainterPath()
    q.addEllipse(r)
    return q


def _poli(*pts):
    q = QPainterPath(P(*pts[0]))
    for a in pts[1:]:
        q.lineTo(*a)
    return q


def _parcial(p, c, f):
    """Desenha a fração f do caminho com a caneta atual e devolve onde parou."""
    n = max(2, int(70 * f) + 2)
    pts = QPolygonF([c.pointAtPercent(max(0.0, min(1.0, f * i / (n - 1)))) for i in range(n)])
    p.setBrush(Qt.NoBrush)
    p.drawPolyline(pts)
    return pts[n - 1]


def _laser(p, q, ligado=True):
    """Cabeçote: caixinha com o feixe caindo em q."""
    _cheio(p, QColor("#6b7686"))
    p.drawRoundedRect(QRectF(q.x() - 9, q.y() - 32, 18, 16), 3, 3)
    if ligado:
        p.setPen(QPen(VERMELHO, 2))
        p.drawLine(P(q.x(), q.y() - 16), q)
        _cheio(p, AMARELO)
        p.drawEllipse(q, 3.5, 3.5)


def _mesa(p):
    p.setPen(QPen(QColor("#4a505a"), 1))
    p.setBrush(ESCURO)
    p.drawRect(QRectF(20, 12, 200, 112))


def _peca():
    """Desenho padrão dos trabalhos: placa com um furo."""
    c = _ret(QRectF(80, 48, 90, 58))
    c.addEllipse(QRectF(112, 64, 26, 26))
    return c


def _botao(p, W, s, cor):
    _cheio(p, cor)
    p.drawRoundedRect(QRectF(W - 62, 16, 38, 18), 4, 4)
    _txt(p, QRectF(W - 62, 16, 38, 18), s, BRANCO, 9)


def _folha(p, x, y, ext, cor=AZUL):
    f = QPainterPath(P(x, y))
    for a, b in ((30, 0), (42, 12), (42, 54), (0, 54)):
        f.lineTo(x + a, y + b)
    f.closeSubpath()
    p.setPen(QPen(ESCURO, 1))
    p.setBrush(QColor("#e8ebf0"))
    p.drawPath(f)
    _cheio(p, cor)
    p.drawRect(QRectF(x, y + 30, 42, 15))
    _txt(p, QRectF(x, y + 30, 42, 15), ext, BRANCO, 8)


def _janela(p, r):
    p.setPen(QPen(CINZA, 1.2))
    p.setBrush(ESCURO)
    p.drawRect(r)
    _cheio(p, QColor("#3a4757"))
    p.drawRect(QRectF(r.x(), r.y(), r.width(), 9))


def _desenho(p, r, cor=AZUL):
    _vazio(p, cor)
    p.drawRect(QRectF(r.x() + 14, r.y() + 24, 40, 26))
    p.setPen(_caneta(VERMELHO))
    p.drawEllipse(QRectF(r.right() - 48, r.bottom() - 44, 30, 30))


def _trio(p, cs, sel=False):
    """Retângulo, círculo e triângulo nos centros cs."""
    for c, (w, h), cor, nome in zip(cs, TAM, (AZUL, VERMELHO, VERDE), "rct"):
        r = _cx(c, w, h)
        _vazio(p, cor)
        if nome == "r":
            p.drawRect(r)
        elif nome == "c":
            p.drawEllipse(r)
        else:
            p.drawPolygon(QPolygonF([P(r.center().x(), r.top()), r.bottomRight(), r.bottomLeft()]))
        if sel:
            _sel(p, r)


TAM = ((52, 26), (28, 28), (36, 20))
SOLTO = (P(72, 32), P(150, 68), P(100, 106))


# ---------- fábricas de cenas ----------
def _mover(fim, legenda, guia=None, ini=SOLTO):
    def cena(p, t, W, H):
        f = _fase(t, 0.3, 0.65)
        if guia and f > 0:
            _vazio(p, AMARELO, 1.2, True)
            p.drawLine(P(*guia[:2]), P(*guia[2:]))
        _trio(p, [_pt(a, b, f) for a, b in zip(ini, fim)], t < 0.65)
        _leg(p, W, H, legenda)
    return cena


def _alinhar(eixo, lado, legenda):
    """lado: -1 borda menor, 0 centro, 1 borda maior."""
    x = {-1: 46, 0: 112, 1: 176}[lado]
    y = {-1: 22, 0: 68, 1: 116}[lado]
    if eixo == "x":
        fim = [P(x - lado * w / 2, c.y()) for c, (w, h) in zip(SOLTO, TAM)]
        return _mover(fim, legenda, (x, 8, x, 126))
    ini = (P(60, 40), P(125, 84), P(188, 62))
    fim = [P(c.x(), y - lado * h / 2) for c, (w, h) in zip(ini, TAM)]
    return _mover(fim, legenda, (20, y, 220, y), ini)


def _iguais(ini, fim, legenda, tam=(30, 30), tam_fim=None):
    """Três quadrados que mudam de lugar e/ou de tamanho."""
    def cena(p, t, W, H):
        f = _fase(t, 0.3, 0.65)
        for k, (a, b) in enumerate(zip(ini, fim)):
            ta = tam[k] if isinstance(tam[0], tuple) else tam
            tb = tam_fim[k] if tam_fim else ta
            r = _cx(_pt(P(*a), P(*b), f), _mix(ta[0], tb[0], f), _mix(ta[1], tb[1], f))
            _vazio(p, (AZUL, VERMELHO, VERDE)[k])
            p.drawRect(r)
            if t < 0.65:
                _sel(p, r)
        _leg(p, W, H, legenda)
    return cena


def _para(fx, fy, legenda, encostar=False):
    """Seleção vai para um ponto da página (fx, fy de 0 a 1); encostar=True para na peça vizinha."""
    def cena(p, t, W, H):
        f = _fase(t, 0.3, 0.7)
        if encostar:
            viz = QRectF(95, 45, 50, 40)
            _vazio(p, CINZA)
            p.drawRect(viz)
            alvo = P(viz.center().x() + (fx * 2 - 1) * 43, viz.center().y() + (fy * 2 - 1) * 35)
            ini = P(viz.center().x() + (fx * 2 - 1) * 92, viz.center().y() + (fy * 2 - 1) * 50)
        else:
            pag = QRectF(50, 12, 140, 112)
            p.setPen(QPen(CINZA, 1))
            p.setBrush(ESCURO)
            p.drawRect(pag)
            alvo = P(_mix(pag.left() + 18, pag.right() - 18, fx), _mix(pag.top() + 15, pag.bottom() - 15, fy))
            ini = P(100, 78) if (fx, fy) == (0.5, 0.5) else P(120, 68)
            if (fx, fy) == (0.5, 0.5):
                ini = P(80, 95)
        r = _cx(_pt(ini, alvo, f), 36, 30)
        _vazio(p)
        p.drawRect(r)
        _sel(p, r) if t < 0.7 else None
        _leg(p, W, H, legenda)
    return cena


_BANDEIRA = _poli((-26, 24), (-26, -24), (24, -24), (6, -8), (24, 8), (-26, 8))


def _transf(tf, legenda, eixo=None):
    """tf(f) -> QTransform aplicado à bandeira; f de 0 a 1."""
    def cena(p, t, W, H):
        f = _fase(t, 0.3, 0.7)
        c = QTransform.fromTranslate(W / 2, 66)
        _vazio(p, QColor("#4d5b73"), 1.5, True)
        p.drawPath(c.map(_BANDEIRA))
        if eixo:
            _vazio(p, AMARELO, 1.2, True)
            p.drawLine(P(*eixo[:2]), P(*eixo[2:]))
        _vazio(p, AZUL, 2.5)
        p.drawPath((tf(f) * c).map(_BANDEIRA))
        _leg(p, W, H, legenda)
    return cena


def _bool(op, legenda):
    a, b = _ret(QRectF(55, 35, 85, 60)), _elip(QRectF(105, 45, 75, 70))

    def cena(p, t, W, H):
        _vazio(p, QColor("#4d5b73"), 1.5, True)
        p.drawPath(a)
        p.drawPath(b)
        if t < 0.4:
            _vazio(p)
            p.drawPath(a)
            _vazio(p, VERMELHO)
            p.drawPath(b)
        else:
            q = QColor(AZUL)
            q.setAlpha(90)
            pedacos = op(a, b)
            for k, r in enumerate(pedacos):
                d = P(0, 0) if len(pedacos) == 1 else P(16 * k - 8, 0)  # cortador: os pedaços se afastam
                p.setPen(_caneta(AZUL, 2.5))
                p.setBrush(q)
                p.drawPath(r.translated(d))
        _leg(p, W, H, "duas formas sobrepostas" if t < 0.4 else legenda)
    return cena


def _selecionar(quais, legenda):
    """quais: índices das formas que ficam selecionadas."""
    def cena(p, t, W, H):
        aberta = _poli((30, 50), (52, 22), (74, 50))
        formas = [(aberta, AZUL), (_ret(QRectF(95, 22, 50, 32)), AZUL), (_elip(QRectF(172, 24, 30, 30)), AZUL),
                  (_ret(QRectF(28, 78, 90, 40)), VERMELHO), (_ret(QRectF(60, 90, 18, 14)), VERMELHO),
                  (_poli((150, 115), (175, 80), (205, 110)), VERMELHO)]
        for i, (c, cor) in enumerate(formas):
            _vazio(p, cor)
            p.drawPath(c)
            if t > 0.35 and i in quais:
                _sel(p, c.boundingRect())
        _leg(p, W, H, legenda)
    return cena


def _entra(ext, legenda="o arquivo vira desenho na mesa", cor=AZUL):
    def cena(p, t, W, H):
        j = QRectF(110, 20, 112, 96)
        _janela(p, j)
        f = _fase(t, 0.1, 0.5)
        if t > 0.5:
            _desenho(p, j)
        else:
            _folha(p, _mix(20, 145, f), 45, ext, cor)
        _leg(p, W, H, legenda)
    return cena


def _sai(ext, legenda, cor=VERDE, n=1):
    def cena(p, t, W, H):
        j = QRectF(18, 20, 112, 96)
        _janela(p, j)
        _desenho(p, j)
        for k in range(n):
            f = _fase(t, 0.15 + 0.12 * k, 0.55 + 0.12 * k)
            if f > 0:
                _folha(p, _mix(60, 176 - 14 * k, f), 36 + 14 * k, ext, cor)
        _leg(p, W, H, legenda)
    return cena


def _pronta(nome):
    def cena(p, t, W, H):
        f = _fase(t, 0.1, 0.65)
        r = QRectF(70, 22, max(4, 100 * f), max(4, 92 * f))
        _vazio(p, QColor("#4d5b73"), 1, True)
        p.drawRect(r)
        _vazio(p, AZUL, 2.5)
        p.drawPath(fp.forma_pronta(nome, r))
        _cursor(p, r.right(), r.bottom(), t < 0.65)
        _leg(p, W, H, "arraste na mesa")
    return cena


def _lista(de, para, legenda):
    """Ordem de corte: a peça marcada muda de posição e os números acompanham."""
    def cena(p, t, W, H):
        f = _fase(t, 0.3, 0.6)
        for i in range(4):
            destino = para if i == de else i + (1 if para <= i < de else -1 if de < i <= para else 0)
            x = _mix(44 + 50 * i, 44 + 50 * destino, f)
            y = 62 - (18 * math.sin(math.pi * f) if i == de else 0)
            _vazio(p, AMARELO if i == de else AZUL)
            p.drawRect(_cx(P(x, y), 36, 36))
            _txt(p, _cx(P(x, y), 36, 36), str((destino if f > 0.5 else i) + 1), BRANCO, 13)
        _leg(p, W, H, legenda)
    return cena


def _painel(nome, lado="d"):
    def cena(p, t, W, H):
        j = QRectF(30, 14, 180, 106)
        _janela(p, j)
        f = _fase(t, 0.2, 0.45) - _fase(t, 0.8, 0.95)
        if lado == "d":
            r = QRectF(j.right() - 74 * f, j.top() + 9, 74 * f, j.height() - 9)
        else:
            r = QRectF(j.left(), j.top() + 9, j.width(), 22 * f)
        _cheio(p, QColor("#3a4757"))
        p.drawRect(r)
        if f > 0.7:
            _txt(p, r, nome, BRANCO, 8, Qt.AlignCenter | Qt.TextWordWrap)
        _vazio(p)
        p.drawRect(QRectF(50, 58, 44, 34))
        _leg(p, W, H, "mostra e esconde")
    return cena


def _zoom(de, ate, legenda):
    def cena(p, t, W, H):
        k = _mix(de, ate, _fase(t, 0.2, 0.7))
        p.save()
        p.translate(W / 2, 65)
        p.scale(k, k)
        _vazio(p, AZUL, 2 / k)
        p.drawRect(QRectF(-34, -22, 68, 44))
        _vazio(p, VERMELHO, 2 / k)
        p.drawEllipse(QRectF(-12, -12, 24, 24))
        p.restore()
        _leg(p, W, H, legenda)
    return cena


# ---------- cenas únicas ----------
def c_novo(p, t, W, H):
    j = QRectF(55, 15, 130, 105)
    _janela(p, j)
    if t < 0.4:
        _desenho(p, j)
    elif t < 0.55:
        _cheio(p, BRANCO)
        p.drawRect(j.adjusted(2, 11, -2, -2))
    _leg(p, W, H, "mesa vazia para começar")


def c_salvar(p, t, W, H):
    j = QRectF(18, 20, 112, 96)
    _janela(p, j)
    _desenho(p, j)
    f = _fase(t, 0.2, 0.6)
    _folha(p, _mix(60, 176, f), 45, ".rbl", VERMELHO)
    if t > 0.65:
        _vazio(p, VERDE, 4)
        p.drawPath(_poli((182, 28), (192, 38), (212, 14)))
    _leg(p, W, H, "guarda tudo no projeto")


def c_imprimir(cores):
    def cena(p, t, W, H):
        f = _fase(t, 0.2, 0.75)
        p.save()
        p.setClipRect(QRectF(0, 62, W, 80))
        _cheio(p, BRANCO)
        r = QRectF(80, 62 - 66 * (1 - f), 80, 66)
        p.drawRect(r)
        _vazio(p, AZUL if cores else ESCURO)
        p.drawRect(QRectF(r.x() + 10, r.y() + 12, 34, 22))
        _vazio(p, VERMELHO if cores else ESCURO)
        p.drawEllipse(QRectF(r.x() + 46, r.y() + 32, 24, 24))
        p.restore()
        _cheio(p, QColor("#6b7686"))
        p.drawRoundedRect(QRectF(62, 28, 116, 36), 5, 5)
        _leg(p, W, H, "no papel, tamanho real 1:1")
    return cena


def c_desfazer(refazer):
    def cena(p, t, W, H):
        f = _fase(t, 0.35, 0.65)
        x = _mix(60, 140, f) if refazer else _mix(140, 60, f)
        _vazio(p, QColor("#4d5b73"), 1.5, True)
        p.drawRect(QRectF(60 if not refazer else 140, 45, 46, 40))
        _vazio(p)
        p.drawRect(QRectF(x, 45, 46, 40))
        _vazio(p, AMARELO, 3)
        s = 1 if refazer else -1
        p.drawPath(_poli((120 - s * 25, 24), (120 + s * 25, 24), (120 + s * 17, 17)))
        p.drawLine(P(120 + s * 25, 24), P(120 + s * 17, 31))
        _leg(p, W, H, "volta para a frente" if refazer else "a última mudança volta atrás")
    return cena


def c_historico(p, t, W, H):
    passos = ("Desenhar", "Mover", "Girar", "Excluir")
    k = 3 - min(3, int(t * 5))
    for i, s in enumerate(passos):
        r = QRectF(20, 14 + 28 * i, 96, 23)
        _cheio(p, VERMELHO if i == k else QColor("#3a4757"))
        p.drawRect(r)
        _txt(p, r, s, BRANCO, 9)
    p.save()
    p.translate(174, 68)
    if k < 3:
        p.rotate(25 if k == 2 else 0)
        _vazio(p)
        p.drawRect(_cx(P(0, 0 if k else 14), 52, 34))
    p.restore()
    _leg(p, W, H, "clique num passo para voltar a ele")


def c_copiar(modo):
    leg = {"copiar": "guarda uma cópia (Ctrl+C)", "colar": "cola a cópia na mesa (Ctrl+V)",
           "recortar": "tira da mesa e guarda (Ctrl+X)", "lugar": "cola exatamente no mesmo lugar",
           "duplicar": "cópia por cima: é só arrastar (Ctrl+D)", "excluir": "apaga o que está selecionado (Del)"}[modo]

    def cena(p, t, W, H):
        r = QRectF(40, 44, 56, 42)
        f = _fase(t, 0.35, 0.7)
        some = modo in ("excluir", "recortar") and t > 0.4
        if not some:
            _vazio(p)
            p.drawRect(r)
            _sel(p, r) if t < 0.5 else None
        elif t < 0.55:
            _vazio(p, VERMELHO, 3)
            p.drawLine(r.topLeft(), r.bottomRight())
            p.drawLine(r.topRight(), r.bottomLeft())
        if modo in ("copiar", "recortar"):
            _cheio(p, QColor("#6b7686"))
            p.drawRoundedRect(QRectF(160, 34, 56, 64), 5, 5)
            _cheio(p, BRANCO)
            p.drawRect(QRectF(166, 42, 44, 50))
            if f > 0:
                _vazio(p, AZUL, 2)
                p.drawRect(QRectF(_mix(40, 172, f), _mix(44, 54, f), _mix(56, 32, f), _mix(42, 24, f)))
        elif modo in ("colar", "duplicar"):
            if f > 0:
                _vazio(p, VERDE)
                p.drawRect(r.translated(90 * f, 0))
                _sel(p, r.translated(90 * f, 0))
                _cursor(p, r.center().x() + 90 * f, 66, t < 0.7)
        elif modo == "lugar" and t > 0.4:
            _vazio(p, VERDE, 2 + 6 * (1 - _fase(t, 0.4, 0.6)))
            p.drawRect(r)
        _leg(p, W, H, leg)
    return cena


def c_nome(p, t, W, H):
    r = QRectF(40, 48, 160, 30)
    p.setPen(QPen(AZUL, 2))
    p.setBrush(ESCURO)
    p.drawRect(r)
    novo = "Tampa da caixa"[: int(max(0, t - 0.35) * 28)]
    _txt(p, r.adjusted(8, 0, 0, 0), "Retângulo 7" if t < 0.35 else novo + "|", BRANCO, 11, Qt.AlignLeft | Qt.AlignVCenter)
    _leg(p, W, H, "nome fácil de achar na lista")


def c_texto_edita(p, t, W, H):
    s = "Ana" if t < 0.4 else ("Ana e Léo"[: 3 + int((t - 0.4) * 18)])
    c = QPainterPath()
    c.addText(P(40, 88), QFont("Segoe UI", 28, QFont.Bold), s)
    _vazio(p)
    p.drawPath(c)
    _leg(p, W, H, "duplo clique também edita")


def c_curvas(p, t, W, H):
    c = QPainterPath()
    c.addText(P(70, 100), QFont("Segoe UI", 64, QFont.Bold), "R")
    if t < 0.4:
        _cheio(p, AZUL)
        p.drawPath(c)
    else:
        _vazio(p)
        p.drawPath(c)
        _cheio(p, AMARELO)
        for i in range(0, c.elementCount(), 2):
            e = c.elementAt(i)
            p.drawRect(_cx(P(e.x, e.y), 5, 5))
    _leg(p, W, H, "texto digitável" if t < 0.4 else "agora são curvas: dá para editar os nós")


# imagens: cena cinza com sol e morro, n × m quadradinhos
def _luz(u, v):
    s = math.hypot(u - 0.68, (v - 0.32) * 0.8)
    if v > 0.72 - 0.35 * math.sin(math.pi * min(1, u * 1.15)):
        return 0.18 + 0.25 * u
    return 1.0 if s < 0.13 else max(0.45, 0.95 - s * 0.6)


_BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def _foto(p, r, filtro, n=36, m=24):
    a, b = r.width() / n, r.height() / m
    p.setPen(Qt.NoPen)
    for i in range(n):
        for j in range(m):
            v = max(0.0, min(1.0, filtro((i + .5) / n, (j + .5) / m, i, j)))
            p.fillRect(QRectF(r.x() + i * a, r.y() + j * b, a + .6, b + .6), QColor.fromRgbF(v, v, v))


FOTO = QRectF(48, 14, 144, 104)


def _ajuste(f, legenda):
    """f(luz, k, i, j) -> luz; k vai e volta de 0 a 1 para mostrar o efeito do campo."""
    def cena(p, t, W, H):
        k = 0.5 - 0.5 * math.cos(2 * math.pi * t)
        _foto(p, FOTO, lambda u, v, i, j: f(_luz(u, v), k, i, j))
        _cheio(p, QColor("#3a4757"))
        p.drawRect(QRectF(202, 20, 6, 92))
        _cheio(p, AMARELO)
        p.drawEllipse(P(205, 112 - 92 * k), 6, 6)
        _leg(p, W, H, legenda)
    return cena


def _pontilha(l, i, j):
    return 1.0 if l > (_BAYER[j % 4][i % 4] + .5) / 16 else 0.0


def _bolinhas(p, r, lado, graus):
    _cheio(p, BRANCO)
    p.drawRect(r)
    p.save()
    p.setClipRect(r)
    _cheio(p, ESCURO)
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    n = int(110 / lado)
    for a in range(-n, n + 1):
        for b in range(-n, n + 1):
            x, y = r.center().x() + (a * c - b * s) * lado, r.center().y() + (a * s + b * c) * lado
            u, v = (x - r.x()) / r.width(), (y - r.y()) / r.height()
            if -.05 < u < 1.05 and -.05 < v < 1.05:
                raio = lado * 0.66 * math.sqrt(max(0, 1 - _luz(u, v)))
                p.drawEllipse(P(x, y), raio, raio)
    p.restore()


def c_modo_imagem(p, t, W, H):
    k = int(t * 4)
    if k == 3:
        _bolinhas(p, FOTO, 7, 45)
    else:
        _foto(p, FOTO, (lambda u, v, i, j: _luz(u, v), lambda u, v, i, j: _pontilha(_luz(u, v), i, j),
                        lambda u, v, i, j: 1.0 if _luz(u, v) > .55 else 0.0)[k], 48, 34)
    _leg(p, W, H, ("tons de cinza", "pontilhado", "limiar: preto e branco", "meio-tom: bolinhas")[k])


def c_meio_tom(angulo):
    def cena(p, t, W, H):
        k = 0.5 - 0.5 * math.cos(2 * math.pi * t)
        _bolinhas(p, FOTO, 8 if angulo else _mix(12, 5, k), 90 * k if angulo else 45)
        _leg(p, W, H, f"grade de pontos a {90 * k:.0f}°" if angulo else "mais células = pontos menores")
    return cena


def c_tracar(p, t, W, H):
    f = _fase(t, 0.3, 0.8)
    _foto(p, QRectF(65, 15, 110, 100), lambda u, v, i, j: .15 if math.hypot(u - .5, v - .5) < .36 else .85, 14, 13)
    p.setPen(_caneta(VERMELHO, 3))
    _parcial(p, _elip(_cx(P(120, 65), 80, 73)), f)
    _leg(p, W, H, "a imagem vira linha de corte")


def c_recortar_img(p, t, W, H):
    molde = _elip(QRectF(80, 20, 88, 88))
    p.save()
    if t > 0.5:
        p.setClipPath(molde)
    _foto(p, FOTO, lambda u, v, i, j: _luz(u, v))
    p.restore()
    _vazio(p, VERMELHO, 2.5)
    p.drawPath(molde)
    _leg(p, W, H, "imagem + forma por cima" if t < 0.5 else "só fica o que está dentro")


def c_bitmap(p, t, W, H):
    c = _cx(P(120, 66), 92, 92)
    if t < 0.4:
        _vazio(p, AZUL, 3)
        p.drawEllipse(c)
    else:
        _foto(p, c, lambda u, v, i, j: .1 if .36 < math.hypot(u - .5, v - .5) < .5 else .95, 18, 18)
    _leg(p, W, H, "vetor (linha)" if t < 0.4 else "imagem (pontinhos)")


def c_texto_caminho(p, t, W, H):
    f = _fase(t, 0.25, 0.7)
    arco = QPainterPath(P(30, 105))
    arco.quadTo(P(120, _mix(105, 5, f)), P(210, 105))
    _vazio(p, CINZA, 1.2, True)
    p.drawPath(arco)
    p.setFont(QFont("Segoe UI", 17, QFont.Bold))
    for i, s in enumerate("REDBLACK"):
        k = .12 + .76 * i / 7
        q = arco.pointAtPercent(k)
        p.save()
        p.translate(q)
        p.rotate(-arco.angleAtPercent(k))
        p.setPen(AZUL)
        p.drawText(QRectF(-14, -28, 28, 24), Qt.AlignCenter, s)
        p.restore()
    _leg(p, W, H, "o texto acompanha a curva")


def c_fechar_tol(p, t, W, H):
    f = _fase(t, .35, .65)
    v = 14 * (1 - f)
    _vazio(p)
    p.drawPath(_poli((60 + v, 110), (180, 110), (180, 30), (60, 30), (60, 110 - v)))
    if f < 1:
        _vazio(p, AMARELO, 1.5, True)
        p.drawEllipse(P(64, 106), 16, 16)
    _leg(p, W, H, "fecha vãos até a medida escolhida")


def c_teclas(p, t, W, H):
    for i, s in enumerate(("Ctrl", "Shift", "R")):
        ap = t * 4 > i + .5
        r = QRectF(38 + 58 * i, 44 + (4 if ap else 0), 48, 36)
        _cheio(p, VERMELHO if ap else QColor("#4a505a"))
        p.drawRoundedRect(r, 6, 6)
        _txt(p, r, s, BRANCO, 11)
    _leg(p, W, H, "escolha a tecla de cada comando")


def c_config(p, t, W, H):
    for i in range(3):
        y, on = 28 + 32 * i, t * 4 > i + .7
        _cheio(p, QColor("#4a505a"))
        p.drawRoundedRect(QRectF(40, y, 96, 8), 4, 4)
        _cheio(p, VERDE if on else QColor("#4a505a"))
        p.drawRoundedRect(QRectF(160, y - 5, 38, 18), 9, 9)
        _cheio(p, BRANCO)
        p.drawEllipse(P(189 if on else 169, y + 4), 7, 7)
    _leg(p, W, H, "do seu jeito, e fica salvo")


def c_mdf(p, t, W, H):
    c = _peca()
    if t < .4:
        _vazio(p)
        p.drawPath(c)
    else:
        p.setPen(QPen(QUEIMADO, 3))
        p.setBrush(MADEIRA)
        p.drawPath(c)
        p.setPen(QPen(QColor("#b5864a"), 1))
        for y in (54, 100):
            p.drawLine(P(84, y), P(166, y))
    _leg(p, W, H, "o desenho" if t < .4 else "como sai do laser no MDF")


def c_medidas_exatas(p, t, W, H):
    d = int(_mix(10, 50, _fase(t, .15, .7)))
    r = _cx(P(96, 66), d * 1.8, d * 1.8)
    _vazio(p)
    p.drawEllipse(r)
    _cheio(p, ESCURO)
    p.drawRect(QRectF(160, 52, 64, 26))
    _txt(p, QRectF(160, 52, 64, 26), f"Ø {d},00", BRANCO, 10)
    _leg(p, W, H, "digite a medida, sai certinho")


def _paralelo(dentro, legenda):
    def cena(p, t, W, H):
        f = _fase(t, .25, .7) * 16
        r = QRectF(75, 38, 90, 56)
        _vazio(p)
        p.drawRect(r)
        _vazio(p, VERMELHO)
        p.drawRoundedRect(r.adjusted(-f, -f, f, f), f, f)
        if dentro and f < 18:
            _vazio(p, VERDE)
            p.drawRect(r.adjusted(f, f, -f, -f))
        _leg(p, W, H, legenda)
    return cena


def c_elastico(p, t, W, H):
    f = _fase(t, .25, .7)
    cs = (P(80, 48), P(158, 56), P(112, 96))
    _trio(p, cs)
    casco = _poli((48, 28), (110, 26), (178, 38), (182, 76), (138, 114), (86, 114), (48, 72), (48, 28))
    p.setPen(_caneta(AMARELO, 2.5))
    _parcial(p, casco, f)
    _leg(p, W, H, "uma linha esticada em volta de tudo")


def c_em_volta(p, t, W, H):
    _trio(p, (P(85, 48), P(150, 62), P(110, 92)))
    p.setPen(_caneta(AMARELO, 2.5))
    q = QPainterPath()
    q.addRoundedRect(QRectF(42, 20, 142, 100), 10, 10)
    _parcial(p, q, _fase(t, .25, .75))
    _leg(p, W, H, "moldura com a margem que você quiser")


def c_encaixar(p, t, W, H):
    f = _fase(t, .3, .7)
    _vazio(p, AMARELO, 2)
    p.drawRect(QRectF(100, 24, 100, 90))
    _vazio(p)
    p.drawPath(fp.forma_pronta("Coração", _cx(_pt(P(52, 68), P(150, 69), f), _mix(56, 88, f), _mix(52, 80, f))))
    _leg(p, W, H, "cabe na caixa sem deformar")


def _nesting(chapas):
    def cena(p, t, W, H):
        f = _fase(t, .25, .7)
        tams = ((44, 34), (30, 48), (44, 30), (24, 24), (24, 20))
        dentro = ((24, 19), (63, 26), (24, 53), (92, 14), (92, 38))
        if chapas:
            fora = ((24, 25), (170, 30), (70, 50), (150, 80), (200, 74))
            for x in (0, 126):
                p.setPen(QPen(CINZA, 1))
                p.setBrush(ESCURO if x == 0 or f < 1 else Qt.NoBrush)
                p.drawRect(QRectF(8 + x, 18, 108, 100))
            ox, oy = 10, 118 - 72
        else:
            fora = ((56, 40), (150, 45), (84, 66), (186, 95), (62, 100))
            p.setPen(QPen(CINZA, 1))
            p.setBrush(ESCURO)
            p.drawRect(QRectF(28, 14, 184, 106))
            ox, oy = 32, 18
        for k, ((w, h), a, b) in enumerate(zip(tams, fora, dentro)):
            _vazio(p, (AZUL, VERMELHO, VERDE, AMARELO, ROSA)[k])
            p.drawRect(_cx(_pt(P(a[0], a[1] + (10 if chapas else 0)), P(ox + b[0], oy + b[1]), f), w, h))
        _leg(p, W, H, "tudo na primeira chapa: sobra uma" if chapas else "junta sem sobrepor: menos sobra")
    return cena


def c_slots(p, t, W, H):
    larg = _mix(8, 22, _fase(t, .3, .7))
    c = _ret(QRectF(40, 40, 160, 70))
    for x in (80, 160):
        c = c.subtracted(_ret(QRectF(x - larg / 2, 34, larg, 42)))
    _vazio(p)
    p.drawPath(c)
    _txt(p, QRectF(0, 12, W, 18), f"encaixe {_mix(2, 3, _fase(t, .3, .7)):.1f} mm", BRANCO)
    _leg(p, W, H, "rasgo na espessura da sua chapa")


def c_grupo(modo, legenda=None):
    leg = legenda or {"agrupar": "viram um só: movem juntos", "auto": "o que está dentro vai junto",
           "desagrupar": "cada peça volta a ser solta"}[modo]

    def cena(p, t, W, H):
        junto = (t > .35) != (modo == "desagrupar")
        d = 26 * _fase(t, .5, .85)
        a = QRectF(60, 34, 80, 64)
        b = _elip(QRectF(84, 50, 32, 32))
        c1 = P(d if junto or modo == "desagrupar" else 0, 0)
        c2 = P(d, 0) if modo != "desagrupar" else P(-d * 1.6, 0)
        _vazio(p)
        p.drawRect(a.translated(c1 if modo != "desagrupar" else P(d, 0)))
        _vazio(p, VERMELHO)
        p.drawPath(b.translated(c2))
        if junto:
            _sel(p, a.translated(c1) if modo != "desagrupar" else a)
        elif modo == "desagrupar":
            _sel(p, a.translated(P(d, 0)))
            _sel(p, b.boundingRect().translated(c2))
        _leg(p, W, H, leg)
    return cena


def c_matriz(circular):
    def cena(p, t, W, H):
        n = 1 + int(_fase(t, .1, .75) * (7.99 if circular else 11.99))
        for k in range(n):
            if circular:
                a = math.radians(-90 + 45 * k)
                c = P(120 + 46 * math.cos(a), 66 + 46 * math.sin(a))
            else:
                c = P(48 + 48 * (k % 4), 30 + 36 * (k // 4))
            _vazio(p, AZUL if k else AMARELO)
            p.drawPath(fp.forma_pronta("Coração", _cx(c, 24, 22)))
        _leg(p, W, H, "cópias em volta de um centro" if circular else "linhas × colunas com espaço certo")
    return cena


def c_copiar_caminho(p, t, W, H):
    c = QPainterPath(P(24, 100))
    c.cubicTo(P(80, -10), P(150, 170), P(216, 34))
    _vazio(p, CINZA, 1.2, True)
    p.drawPath(c)
    for k in range(1 + int(_fase(t, .1, .8) * 6.99)):
        _vazio(p)
        p.drawEllipse(c.pointAtPercent(k / 6), 9, 9)
    _leg(p, W, H, "cópias espalhadas pela linha")


def c_ancora(prende):
    def cena(p, t, W, H):
        d = 60 * _fase(t, .4, .85)
        a, b = QRectF(40, 34, 60, 44), QRectF(56, 90, 26, 20)
        _vazio(p, AMARELO)
        p.drawRect(a.translated(d, 0))
        _vazio(p)
        rb = b.translated(d if prende else 0, 0)
        p.drawRect(rb)
        if prende or t < .4:
            _vazio(p, ROSA, 1.5, True)
            p.drawLine(a.translated(d, 0).center(), rb.center())
        _cursor(p, 76 + d, 60, .4 < t < .85)
        _leg(p, W, H, "mexeu na âncora, o preso vai junto" if prende else "solto: não acompanha mais")
    return cena


def c_cadeado(fecha):
    def cena(p, t, W, H):
        r = QRectF(60, 40, 90, 60)
        tranca = (t > .3) == fecha
        d = 0 if tranca or t < .45 else 36 * _fase(t, .5, .85)
        _vazio(p)
        p.drawRect(r.translated(d, 0))
        y = 60 if tranca else 53
        _vazio(p, AMARELO, 3)
        p.drawArc(QRectF(97 + d, y - 6, 16, 20), 0, 180 * 16)
        _cheio(p, AMARELO)
        p.drawRect(QRectF(94 + d, 66, 22, 17))
        _cursor(p, 130 + (d if d else 30 * _fase(t, .5, .85)), 85, t > .5)
        _leg(p, W, H, "travado: não sai do lugar" if fecha else "destravado: pode mover")
    return cena


def c_dois_pontos(p, t, W, H):
    f = _fase(t, .35, .8)
    p.save()
    p.translate(70, 104)
    p.rotate(-32 * f)
    p.scale(1 + .45 * f, 1 + .45 * f)
    _vazio(p)
    p.drawRect(QRectF(0, -34, 72, 34))
    _cheio(p, VERDE)
    p.drawEllipse(P(72, 0), 4, 4)
    p.restore()
    _cheio(p, VERMELHO)
    p.drawEllipse(P(70, 104), 5, 5)
    _vazio(p, AMARELO, 1.5, True)
    p.drawEllipse(P(158.5, 48.7), 7, 7)
    _leg(p, W, H, "1 fixo, 2 na peça, 3 onde deve ficar")


# ---------- barras e vista ----------
def c_ima(p, t, W, H):
    f = _fase(t, .2, .55)
    _vazio(p)
    p.drawRect(QRectF(50, 45, 60, 50))
    q = _pt(P(195, 112), P(110, 45), f)
    _vazio(p, VERDE)
    p.drawLine(P(190, 24), q)
    if f > .95:
        _vazio(p, AMARELO, 2.5)
        p.drawEllipse(q, 8, 8)
    _cursor(p, q.x(), q.y(), True)
    _leg(p, W, H, "gruda no canto, sem errar")


def c_grade(p, t, W, H):
    if .2 < t < .8:
        p.setPen(QPen(QColor("#525a66"), 1))
        for x in range(20, 230, 20):
            p.drawLine(P(x, 8), P(x, 126))
        for y in range(10, 130, 19):
            p.drawLine(P(14, y), P(226, y))
    _vazio(p)
    p.drawRect(QRectF(80, 48, 80, 38))
    _leg(p, W, H, "liga e desliga as linhas da mesa")


def c_mostra_medidas(p, t, W, H):
    w = _mix(60, 130, .5 - .5 * math.cos(2 * math.pi * t))
    r = QRectF(50, 45, w, 60)
    _vazio(p)
    p.drawRect(r)
    _txt(p, QRectF(r.x(), 24, w, 18), f"{w / 2:.1f} mm")
    _txt(p, QRectF(r.right() + 4, 62, 48, 18), "30 mm")
    _leg(p, W, H, "as medidas aparecem na peça")


def c_previa(p, t, W, H):
    _mesa(p)
    furo, fora = _elip(QRectF(112, 64, 26, 26)), _ret(QRectF(80, 48, 90, 58))
    p.setPen(_caneta(AZUL, 2.5))
    if t < .35:
        q = _parcial(p, furo, t / .35)
    else:
        p.drawPath(furo)
        p.setPen(_caneta(VERDE, 1, True))
        p.drawLine(P(138, 77), P(80, 48))
        p.setPen(_caneta(AZUL, 2.5))
        q = _parcial(p, fora, min(1, (t - .35) / .55))
    _cheio(p, AMARELO)
    p.drawEllipse(q, 4, 4)
    _txt(p, QRectF(150, 14, 66, 16), f"0:{int(t * 48):02d}", BRANCO)
    _leg(p, W, H, "1º o furo, depois o contorno")


def c_tela_corte(p, t, W, H):
    _janela(p, QRectF(26, 12, 188, 110))
    p.setPen(_caneta(VERDE, 2.5))
    _parcial(p, _ret(QRectF(44, 34, 74, 50)), t)
    _txt(p, QRectF(126, 28, 84, 26), f"{int(t * 100)} %", BRANCO, 15)
    for s, x, cor in (("PAUSAR", 40, QColor("#b8860b")), ("PARAR", 126, VERMELHO)):
        _cheio(p, cor)
        p.drawRoundedRect(QRectF(x, 93, 76, 22), 4, 4)
        _txt(p, QRectF(x, 93, 76, 22), s, BRANCO, 9)
    _leg(p, W, H, "acompanhe de longe, botões grandes")


def c_camera(p, t, W, H):
    _mesa(p)
    if t > .25:
        _cheio(p, MADEIRA)
        p.drawPolygon(QPolygonF([P(55, 45), P(170, 35), P(180, 105), P(62, 112)]))
    f = _fase(t, .45, .8)
    _vazio(p)
    p.drawPath(fp.forma_pronta("Estrela de 5 pontas", _cx(_pt(P(195, 45), P(116, 74), f), 44, 42)))
    _cheio(p, QColor("#6b7686"))
    p.drawRoundedRect(QRectF(104, 2, 32, 16), 4, 4)
    _cheio(p, AZUL)
    p.drawEllipse(P(120, 11), 5, 5)
    _leg(p, W, H, "a foto da mesa mostra onde gravar")


def c_celular(p, t, W, H):
    _mesa(p)
    p.setPen(_caneta(AZUL))
    q = _parcial(p, _ret(QRectF(34, 50, 74, 50)), min(t, .6) / .75)
    _laser(p, q, t < .6)
    _cheio(p, QColor("#0d0f12"))
    p.drawRoundedRect(QRectF(150, 18, 56, 98), 8, 8)
    for i, (s, cor) in enumerate((("Pausar", QColor("#b8860b")), ("PARAR", VERMELHO))):
        r = QRectF(155, 58 + 26 * i, 46, 21)
        _cheio(p, cor if not (i == 0 and .55 < t < .7) else BRANCO)
        p.drawRoundedRect(r, 4, 4)
        _txt(p, r, s, BRANCO, 7)
    _txt(p, QRectF(150, 28, 56, 20), f"{int(min(t, .6) * 100)} %", BRANCO, 11)
    _leg(p, W, H, "pausou no celular, parou na máquina")


def c_pesquisa(p, t, W, H):
    s = "girar"[: 1 + int(t * 9)]
    _cheio(p, ESCURO)
    p.drawRect(QRectF(36, 18, 168, 26))
    _txt(p, QRectF(44, 18, 150, 26), s + "|", BRANCO, 11, Qt.AlignLeft | Qt.AlignVCenter)
    if t > .5:
        for i, r in enumerate(("Girar 90° horário", "Girar 90° anti-horário")):
            q = QRectF(36, 50 + 27 * i, 168, 24)
            _cheio(p, VERMELHO if i == 0 else QColor("#3a4757"))
            p.drawRect(q)
            _txt(p, q, r, BRANCO, 9)
    _leg(p, W, H, "digite o que quer fazer")


def c_sobre(p, t, W, H):
    c = QPainterPath()
    c.addText(P(32, 78), QFont("Segoe UI", 28, QFont.Bold), "RedBlack")
    p.save()
    p.setClipRect(QRectF(0, 0, 32 + 185 * _fase(t, .05, .75), H))
    _vazio(p, VERMELHO)
    p.drawPath(c)
    p.restore()
    _leg(p, W, H, "versão e créditos")


def c_layout(p, t, W, H):
    f = _fase(t, .35, .7)
    _janela(p, QRectF(30, 14, 180, 106))
    _cheio(p, QColor("#4a5a70"))
    p.drawRect(QRectF(_mix(70, 150, f), _mix(50, 23, f), 60, _mix(50, 97, f)))
    _cheio(p, VERMELHO)
    p.drawRect(QRectF(_mix(120, 30, f), _mix(90, 23, f), _mix(50, 12, f), _mix(12, 97, f)))
    _leg(p, W, H, "barras e painéis voltam ao lugar")


def c_notas(p, t, W, H):
    _cheio(p, AMARELO)
    p.drawRect(QRectF(66, 14, 108, 106))
    linhas = ("MDF 3 mm", "2 peças p/ Ana", "entregar 6ª")
    n = int(t * 46)
    for i, s in enumerate(linhas):
        _txt(p, QRectF(74, 24 + 28 * i, 96, 22), s[: max(0, n - 13 * i)], ESCURO, 9, Qt.AlignLeft | Qt.AlignVCenter)
    _leg(p, W, H, "recado guardado no projeto")


# ---------- camada ----------
def _varredura(p, r, f, passo=7, vertical=False, cor=AZUL, volta=True):
    """Gravação linha a linha até a fração f; devolve onde está o laser."""
    n = int((r.width() if vertical else r.height()) / passo)
    k = f * n
    p.setPen(_caneta(cor, 2))
    q = r.topLeft()
    for i in range(min(n, int(k) + 1)):
        g = min(1.0, k - i)
        if vertical:
            x = r.x() + passo * (i + .5)
            a, b = P(x, r.top()), P(x, r.bottom())
        else:
            y = r.y() + passo * (i + .5)
            a, b = P(r.left(), y), P(r.right(), y)
        if volta and i % 2:
            a, b = b, a
        q = _pt(a, b, g)
        if g > 0:
            p.drawLine(a, q)
    return q


QUADRO = QRectF(60, 42, 120, 74)


def c_varre(vertical=False, volta=True, legenda=""):
    def cena(p, t, W, H):
        _vazio(p, CINZA, 1)
        p.drawRect(QUADRO)
        _laser(p, _varredura(p, QUADRO, min(1, t * 1.1), 9, vertical, AZUL, volta))
        _leg(p, W, H, legenda)
    return cena


def c_hachura(p, t, W, H):
    _varredura(p, QUADRO, min(1, t * 2.2), 9)
    if t > .5:
        _varredura(p, QUADRO, min(1, (t - .5) * 2.2), 9, True, VERMELHO)
    _leg(p, W, H, "1ª passada deitada" if t < .5 else "2ª passada em pé: fundo mais liso")


def c_angulo(p, t, W, H):
    a = 90 * (.5 - .5 * math.cos(2 * math.pi * t))
    p.save()
    p.setClipRect(QUADRO)
    p.translate(QUADRO.center())
    p.rotate(-a)
    p.setPen(_caneta(AZUL, 2))
    for y in range(-90, 91, 8):
        p.drawLine(P(-90, y), P(90, y))
    p.restore()
    _vazio(p, CINZA, 1)
    p.drawRect(QUADRO)
    _txt(p, QRectF(0, 14, W, 20), f"{a:.0f}°", BRANCO, 11)
    _leg(p, W, H, "inclinação das linhas de gravação")


def c_angulo_inc(p, t, W, H):
    p.save()
    p.setClipRect(QUADRO)
    p.translate(QUADRO.center())
    for k in range(1 + int(t * 3.4)):
        p.setPen(_caneta((AZUL, VERMELHO, VERDE, AMARELO)[k], 1.6))
        p.save()
        p.rotate(-45 * k)
        for y in range(-90, 91, 11):
            p.drawLine(P(-90, y), P(90, y))
        p.restore()
    p.restore()
    _leg(p, W, H, "cada passada gira mais um pouco")


def c_intervalo(p, t, W, H):
    passo = _mix(4, 14, .5 + .5 * math.cos(2 * math.pi * t))
    _varredura(p, QUADRO, 1, passo)
    _leg(p, W, H, "perto: escuro e lento" if passo < 8 else "longe: claro e rápido")


def c_sobrevarre(p, t, W, H):
    r = QRectF(85, 42, 70, 74)
    _vazio(p, CINZA, 1)
    p.drawRect(r)
    k = (t * 4) % 1
    i = int(t * 4)
    y = r.y() + 10 + 17 * i
    for j in range(i):
        p.setPen(_caneta(AZUL, 2.5))
        p.drawLine(P(r.left(), y - 17 * (i - j)), P(r.right(), y - 17 * (i - j)))
    x = _mix(50, 190, k if i % 2 == 0 else 1 - k)
    p.setPen(_caneta(CINZA, 1, True))
    p.drawLine(P(50, y), P(190, y))
    _laser(p, P(x, y), r.left() < x < r.right())
    _leg(p, W, H, "freia fora da peça, com o laser apagado")


def c_juntas(p, t, W, H):
    a, b = QRectF(35, 46, 60, 66), QRectF(145, 46, 60, 66)
    n = 7
    k = t * n * 1.1
    q = a.topLeft()
    for i in range(min(n, int(k) + 1)):
        y = a.y() + 5 + 9.5 * i
        g = min(1, k - i)
        x = _mix(35, 205, g)
        p.setPen(_caneta(AZUL, 3))
        p.drawLine(P(35, y), P(min(x, 95), y))
        if x > 145:
            p.drawLine(P(145, y), P(x, y))
        q = P(x, y)
    _vazio(p, CINZA, 1)
    p.drawRect(a)
    p.drawRect(b)
    _laser(p, q, not 95 < q.x() < 145)
    _leg(p, W, H, "a mesma linha pega as duas formas")


def c_flood(p, t, W, H):
    a, b, c = QRectF(60, 40, 26, 60), QRectF(154, 40, 26, 60), QRectF(60, 100, 120, 18)
    f = t * 3.1
    q = a.topLeft()
    for k, r in enumerate((a, c, b)):
        if f > k:
            q = _varredura(p, r, min(1, f - k), 6)
    _vazio(p, CINZA, 1)
    p.drawPath(_poli((60, 40), (86, 40), (86, 100), (154, 100), (154, 40), (180, 40), (180, 118), (60, 118), (60, 40)))
    _laser(p, q)
    _leg(p, W, H, "termina um pedaço, sem passar no vazio")


def c_modo(p, t, W, H):
    k = int(t * 3)
    if k == 0:
        p.setPen(_caneta(AZUL, 3))
        _parcial(p, _ret(QUADRO), min(1, t * 3.6))
    elif k == 1:
        _varredura(p, QUADRO, min(1, (t * 3 - 1) * 1.2), 6)
    else:
        _foto(p, QUADRO, lambda u, v, i, j: _luz(u, v), 30, 18)
    _leg(p, W, H, ("Linha: corta ou risca", "Preenchimento: grava por dentro", "Imagem: grava foto")[k])


def c_velocidade(p, t, W, H):
    for y, v, s in ((46, 1.0, "devagar: queima mais"), (96, 2.6, "rápido: queima menos")):
        f = min(1, t * v)
        p.setPen(QPen(QUEIMADO if v == 1 else QColor("#8a6236"), 9 if v == 1 else 4))
        p.drawLine(P(30, y), P(30 + 180 * f, y))
        _laser(p, P(30 + 180 * f, y))
        _txt(p, QRectF(0, y + 6, W, 16), s, BRANCO, 8)
    _leg(p, W, H, "mesma potência")


def _corte_lado(p, prof):
    """Chapa vista de lado com um sulco de profundidade prof (0 a 1)."""
    _cheio(p, MADEIRA)
    p.drawRect(QRectF(30, 66, 180, 44))
    _cheio(p, FUNDO if prof >= 1 else QUEIMADO)
    p.drawRect(QRectF(114, 66, 12, 44 * min(1, prof)))


def c_potencia(p, t, W, H):
    k = .5 - .5 * math.cos(2 * math.pi * t)
    _corte_lado(p, .15 + .85 * k)
    p.setPen(QPen(VERMELHO, 1 + 5 * k))
    p.drawLine(P(120, 34), P(120, 66 + 44 * (.15 + .85 * k)))
    _laser(p, P(120, 50), False)
    _txt(p, QRectF(136, 30, 80, 20), f"{10 + 75 * k:.0f} %", BRANCO, 12)
    _leg(p, W, H, "mais força = mais fundo (nunca 100 %)")


def c_pot_min(p, t, W, H):
    c = _poli((50, 110), (50, 40), (190, 40), (190, 110))
    p.setPen(_caneta(AZUL, 3))
    q = _parcial(p, c, t)
    canto = min(math.hypot(q.x() - x, q.y() - 40) for x in (50, 190)) < 22
    _laser(p, q)
    _txt(p, QRectF(80, 66, 80, 22), "20 %" if canto else "85 %", AMARELO if canto else BRANCO, 13)
    _leg(p, W, H, "no canto freia e baixa a força")


def c_passadas(p, t, W, H):
    k = min(2, int(t * 3))
    _corte_lado(p, (k + _fase(t * 3 - k, 0, .8)) / 3)
    _laser(p, P(120, 66 + 14 * k))
    _txt(p, QRectF(140, 28, 80, 20), f"{k + 1}ª passada", BRANCO)
    _leg(p, W, H, "repete a linha, cada vez mais fundo")


def c_kerf(p, t, W, H):
    f = _fase(t, .3, .7) * 8
    r = QRectF(70, 32, 100, 80)
    p.setPen(QPen(QColor(224, 49, 59, 90), 8))
    p.setBrush(Qt.NoBrush)
    p.drawRect(r.adjusted(-f / 2, -f / 2, f / 2, f / 2))
    _vazio(p, AZUL, 1.6)
    p.drawRect(r)
    _leg(p, W, H, "o laser come da peça" if t < .5 else "corta por fora: medida exata")


def c_guias(p, t, W, H):
    r = QRectF(65, 28, 110, 84)
    q = _ret(r)
    f = _fase(t, .05, .75)
    p.setPen(_caneta(AZUL, 2.5))
    onde = _parcial(p, q, f)
    for x, y in ((120, 28), (120, 112)):
        p.fillRect(_cx(P(x, y), 14, 8), MADEIRA)
    if t < .75:
        _laser(p, onde, not (abs(onde.x() - 120) < 7))
    _leg(p, W, H, "pontinhos sem cortar seguram a peça")


def c_sobrecorte(p, t, W, H):
    r = QRectF(70, 36, 100, 74)
    p.setPen(_caneta(AZUL, 2.5))
    q = _parcial(p, _ret(r), min(1, t / .65))
    if t > .65:
        q = _pt(r.topLeft(), P(r.left() + 34, r.top()), _fase(t, .65, .85))
        p.setPen(_caneta(AMARELO, 5))
        p.drawLine(r.topLeft(), q)
    _laser(p, q)
    _leg(p, W, H, "passa do começo: a peça solta de vez")


def c_lead(saida):
    def cena(p, t, W, H):
        r = QRectF(80, 40, 90, 66)
        fora, canto = P(56, 40), r.topLeft()
        a, b = (.0, .65) if saida else (.25, .9)
        p.setPen(_caneta(AZUL, 2.5))
        f = max(0, min(1, (t - a) / (b - a)))
        q = _parcial(p, _ret(r), f) if f > 0 else canto
        g = _fase(t, .68, .9) if saida else _fase(t, 0, .22)
        if g > 0:
            p.setPen(_caneta(AMARELO, 3))
            i, j = (canto, fora) if saida else (fora, canto)
            p.drawLine(i, _pt(i, j, g))
            if (saida and t > .68) or (not saida and t < .25):
                q = _pt(i, j, g)
        _laser(p, q)
        _leg(p, W, H, "termina na sobra" if saida else "começa na sobra: sem marca na peça")
    return cena


def c_picote(p, t, W, H):
    q = _ret(QRectF(65, 34, 110, 78))
    f = _fase(t, .05, .85)
    n = 26
    p.setPen(_caneta(AZUL, 3))
    for i in range(n):
        if (i + .6) / n <= f:
            p.drawLine(q.pointAtPercent(i / n), q.pointAtPercent((i + .6) / n))
    k = f * n % 1
    _laser(p, q.pointAtPercent(f), k < .6 and t < .85)
    _leg(p, W, H, "corta, pula, corta: fácil de destacar")


def c_ar(p, t, W, H):
    _corte_lado(p, .5 + .5 * t)
    _laser(p, P(120, 66))
    for k in range(7):
        g = (t * 3 + k / 7) % 1
        _cheio(p, QColor(120, 190, 255, int(220 * (1 - g))))
        p.drawEllipse(P(120 + (k - 3) * 16 * g, 50 + 20 * g), 3, 3)
    _leg(p, W, H, "o sopro leva a fumaça e a chama")


def c_subcamada(p, t, W, H):
    r = QRectF(70, 36, 100, 76)
    _varredura(p, r, min(1, t * 2.1), 7)
    if t > .5:
        p.setPen(_caneta(VERMELHO, 3))
        _parcial(p, _ret(r), min(1, (t - .5) * 2.2))
    _leg(p, W, H, "1º grava" if t < .5 else "2º corta: a mesma forma, dois passes")


# ---------- máquina ----------
def c_conectar(p, t, W, H):
    f = _fase(t, .2, .5)
    _janela(p, QRectF(18, 36, 66, 52))
    _mesa_x = QRectF(160, 36, 62, 52)
    p.setPen(QPen(VERDE if f >= 1 else CINZA, 2))
    p.setBrush(ESCURO)
    p.drawRect(_mesa_x)
    p.setPen(QPen(AMARELO, 4))
    p.drawLine(P(84, 62), P(_mix(100, 160, f), 62))
    if t > .55:
        for k in range(3):
            _cheio(p, VERDE)
            p.drawEllipse(P(88 + ((t * 3 + k / 3) % 1) * 68, 62), 3, 3)
    _leg(p, W, H, "liga o programa na máquina" if t < .55 else "conectada: só lendo o estado")


def c_relatorio(p, t, W, H):
    _sai("JSON", "guarda as configurações da placa")(p, t, W, H)


def c_liberar(p, t, W, H):
    _mesa(p)
    ab = t > .4
    _vazio(p, AMARELO, 4)
    p.drawArc(QRectF(49, 40 if not ab else 32, 22, 26), 0, 180 * 16)
    _cheio(p, AMARELO)
    p.drawRect(QRectF(44, 54, 32, 26))
    _laser(p, P(120 + (55 * math.sin((t - .4) * 10) if ab else 0) + 20, 100), False)
    _leg(p, W, H, "travada: não se mexe" if not ab else "liberada: pode mover e cortar")


def _jog(dx, dy, legenda):
    def cena(p, t, W, H):
        _mesa(p)
        f = _fase(t, .2, .6)
        q = P(120 + 62 * dx * f, 78 - 30 * dy * f)
        _vazio(p, CINZA, 1, True)
        p.drawLine(P(120, 78), q)
        _laser(p, q, False)
        _leg(p, W, H, legenda)
    return cena


def c_origem(p, t, W, H):
    _mesa(p)
    _laser(p, _pt(P(165, 60), P(24, 120), _fase(t, .2, .7)), False)
    _vazio(p, AMARELO, 2)
    p.drawEllipse(P(24, 120), 6, 6)
    _leg(p, W, H, "volta ao canto zero, laser apagado")


def c_home(p, t, W, H):
    _mesa(p)
    f = _fase(t, .1, .55)
    q = _pt(P(150, 60), P(30, 112), f)
    _cheio(p, VERDE if f >= 1 else VERMELHO)
    p.drawRect(QRectF(14, 100, 8, 18))
    p.drawRect(QRectF(26, 122, 18, 8))
    _laser(p, q if t < .7 else P(30 + 6 * _fase(t, .7, .85), 112 - 6 * _fase(t, .7, .85)), False)
    _leg(p, W, H, "acha as chaves: sabe onde está")


def c_enquadrar(fraco):
    def cena(p, t, W, H):
        _mesa(p)
        _vazio(p, QColor("#4d5b73"), 1.5)
        p.drawPath(fp.forma_pronta("Estrela de 5 pontas", QRectF(85, 46, 70, 66)))
        p.setPen(_caneta(VERMELHO if fraco else AMARELO, 1.5, True))
        q = _parcial(p, _ret(QRectF(85, 46, 70, 66)), t)
        _laser(p, q, fraco)
        _leg(p, W, H, "luz fraca mostra o retângulo" if fraco else "passeia em volta: vê se cabe")
    return cena


def c_contorno(p, t, W, H):
    _mesa(p)
    c = fp.forma_pronta("Estrela de 5 pontas", QRectF(80, 40, 80, 74))
    _vazio(p, QColor("#4d5b73"), 1.5)
    p.drawPath(c)
    p.setPen(_caneta(AMARELO, 2, True))
    _laser(p, _parcial(p, c, t), False)
    _leg(p, W, H, "segue a borda certinha da peça")


def c_def_origem(zera):
    def cena(p, t, W, H):
        _mesa(p)
        q = P(110, 84)
        _laser(p, q, False)
        alvo = P(24, 120) if zera and t > .45 else q
        if zera or t > .35:
            _vazio(p, AMARELO, 2)
            p.drawLine(alvo, alvo + P(26, 0))
            p.drawLine(alvo, alvo - P(0, 26))
            p.drawEllipse(alvo, 5, 5)
        if not zera and t > .55:
            _vazio(p)
            p.drawRect(QRectF(q.x(), q.y() - 34, 52, 34))
        _leg(p, W, H, "o zero volta ao canto da mesa" if zera else "o desenho começa aqui")
    return cena


def c_alarme(p, t, W, H):
    ok = t > .5
    _cheio(p, VERDE if ok else (VERMELHO if int(t * 12) % 2 else QColor("#7a1c22")))
    p.drawRoundedRect(QRectF(50, 40, 140, 50), 8, 8)
    _txt(p, QRectF(50, 40, 140, 50), "Pronta" if ok else "ALARME", BRANCO, 16)
    _leg(p, W, H, "confira a máquina antes de desbloquear")


def c_mira(p, t, W, H):
    _mesa(p)
    q = P(120, 86)
    on = .25 < t < .85
    _laser(p, q, False)
    if on:
        _cheio(p, QColor(224, 49, 59, 80))
        p.drawEllipse(q, 9 + 2 * math.sin(t * 30), 9 + 2 * math.sin(t * 30))
        _cheio(p, VERMELHO)
        p.drawEllipse(q, 3, 3)
    _leg(p, W, H, "pontinho de luz para mirar")


def c_soltar(p, t, W, H):
    _mesa(p)
    x = 120 + 55 * math.sin(2 * math.pi * t)
    _laser(p, P(x, 86), False)
    _cursor(p, x + 4, 62, True)
    _leg(p, W, H, "mova o cabeçote com a mão")


def _trabalho(modo, legenda):
    def cena(p, t, W, H):
        _mesa(p)
        r = _ret(QRectF(60, 48, 110, 62))
        ligado, f, ini = True, t, 0.0
        if modo == "pausar":
            f, ligado = min(t, .45) if t < .75 else .45 + (t - .75) * 1.6, not .45 < t < .75
            _botao(p, W, "▶" if ligado else "❚❚", VERDE if ligado else QColor("#b8860b"))
        elif modo == "parar":
            f, ligado = min(t, .5), t < .5
            _botao(p, W, "▶" if ligado else "■", VERDE if ligado else VERMELHO)
        elif modo in ("retomar", "de"):
            ini = .45
            f = ini + max(0, t - .25) * .75
            ligado = t > .25
            _vazio(p, QUEIMADO if modo == "retomar" else QColor("#4d5b73"), 3)
            p.setPen(_caneta(CINZA, 2, modo == "de"))
            _parcial(p, r, ini)
        else:
            _botao(p, W, "▶", VERDE)
        p.setPen(_caneta(AZUL, 3))
        if ini:
            n = 40
            pts = [r.pointAtPercent(min(1, ini + (f - ini) * i / n)) for i in range(n + 1)]
            p.drawPolyline(QPolygonF(pts))
            q = pts[-1]
        else:
            q = _parcial(p, r, f)
        _laser(p, q, ligado)
        _leg(p, W, H, legenda)
    return cena


def c_so_selecao(p, t, W, H):
    _mesa(p)
    a, b = QRectF(42, 48, 60, 50), QRectF(134, 48, 60, 50)
    _vazio(p, QColor("#4d5b73"))
    p.drawRect(a)
    p.drawRect(b)
    _sel(p, b)
    p.setPen(_caneta(AZUL, 3))
    _laser(p, _parcial(p, _ret(b), t))
    _leg(p, W, H, "corta só a peça marcada")


def c_reref(p, t, W, H):
    _mesa(p)
    c = _ret(QRectF(80, 46, 100, 62))
    p.setPen(_caneta(AZUL, 3))
    if t < .35 or t > .75:
        f = t if t < .35 else .35 + (t - .75) * 1.6
        _laser(p, _parcial(p, c, f))
    else:
        q0 = _parcial(p, c, .35)
        k = math.sin(math.pi * (t - .35) / .4)
        _laser(p, _pt(q0, P(26, 118), min(1, k * 1.3)), False)
    _leg(p, W, H, "confere o zero no meio e continua")


def c_som(p, t, W, H):
    _cheio(p, BRANCO)
    p.drawPolygon(QPolygonF([P(80, 58), P(96, 58), P(114, 40), P(114, 92), P(96, 74), P(80, 74)]))
    for k in range(3):
        if t * 4 > k + .5:
            _vazio(p, AMARELO, 3)
            p.drawArc(_cx(P(114, 66), 36 + 30 * k, 36 + 30 * k), -45 * 16, 90 * 16)
    _leg(p, W, H, "avisa quando termina ou dá erro")


def c_xy(p, t, W, H):
    k = t * 1.1
    for a, b, v, s in ((P(40, 100), P(180, 100), .8, "X mais devagar"), (P(40, 100), P(40, 20), 1.0, "Y")):
        q = _pt(a, b, min(1, k * v))
        p.setPen(_caneta(AZUL if s == "Y" else VERMELHO, 4))
        p.drawLine(a, q)
        _cheio(p, AMARELO)
        p.drawEllipse(q, 5, 5)
    _txt(p, QRectF(70, 80, 130, 16), "X mais devagar", VERMELHO)
    _txt(p, QRectF(46, 30, 90, 16), "Y normal", AZUL, 9, Qt.AlignLeft)
    _leg(p, W, H, "os dois lados cortam por igual")


def c_precisao(p, t, W, H):
    r = QRectF(74, 26, 84, 84)
    _vazio(p)
    p.drawRect(r)
    f = _fase(t, .2, .6)
    p.setPen(_caneta(AMARELO, 2, True))
    if t < .65:
        p.drawLine(P(74, 18), P(74 + 84 * f, 18))
        _txt(p, QRectF(162, 8, 74, 18), f"{100 * f:.1f} mm")
    else:
        p.drawLine(r.topLeft(), r.bottomRight())
        p.drawLine(r.topRight(), r.bottomLeft())
    _leg(p, W, H, "meça os lados" if t < .65 else "diagonais iguais = no esquadro")


def c_teste_mat(escolhe):
    def cena(p, t, W, H):
        n = 20 if escolhe else int(t * 26)
        for k in range(min(20, n)):
            i, j = k % 5, k // 5
            v = max(30, 215 - 34 * j - 14 * (4 - i) * 1.4)
            r = QRectF(52 + 28 * i, 12 + 28 * j, 24, 24)
            _cheio(p, QColor(int(v), int(v * .75), int(v * .45)))
            p.drawRect(r)
            if escolhe and k == 12 and t > .4:
                _vazio(p, VERDE, 3)
                p.drawRect(r)
        if escolhe:
            _cursor(p, _mix(210, 120, _fase(t, .1, .4)), _mix(120, 80, _fase(t, .1, .4)), .4 < t < .55)
        _leg(p, W, H, "o melhor vira um material salvo" if escolhe else "cada quadrado: força × velocidade")
    return cena


def c_material(p, t, W, H):
    f = _fase(t, .2, .6)
    _cheio(p, MADEIRA)
    p.drawRect(QRectF(_mix(24, 126, f), 44, 66, 44))
    _txt(p, QRectF(_mix(24, 126, f), 44, 66, 44), "MDF 3", ESCURO, 11)
    _vazio(p, CINZA)
    p.drawRect(QRectF(120, 38, 78, 56))
    if t > .6:
        _txt(p, QRectF(100, 14, 118, 20), "630 · 85 % · 2×", BRANCO)
    _leg(p, W, H, "velocidade e força já certas")


def _rotativo(legenda, texto=lambda f: "", voltas=1.0):
    def cena(p, t, W, H):
        f = _fase(t, .1, .85)
        r = QRectF(40, 40, 160, 66)
        _cheio(p, QColor("#8d97a6"))
        p.drawRoundedRect(r, 6, 6)
        p.setPen(QPen(QColor("#6b7686"), 2))
        p.save()
        p.setClipRect(r)
        for k in range(6):
            a = (k / 6 + f * voltas) * 2 * math.pi
            if math.cos(a) > 0:
                y = r.center().y() + math.sin(a) * 33
                p.setPen(QPen(VERMELHO if k == 0 else QColor("#6b7686"), 3 if k == 0 else 1.5))
                p.drawLine(P(r.left(), y), P(r.right(), y))
        p.restore()
        _laser(p, P(120, 40))
        _txt(p, QRectF(140, 12, 90, 20), texto(f), BRANCO, 10)
        _leg(p, W, H, legenda)
    return cena


def c_mesa_config(p, t, W, H):
    f = _fase(t, .2, .7)
    r = QRectF(40, 118 - _mix(50, 96, f), _mix(80, 150, f), _mix(50, 96, f))
    p.setPen(QPen(AZUL, 2))
    p.setBrush(ESCURO)
    p.drawRect(r)
    _cheio(p, AMARELO)
    p.drawEllipse(r.bottomLeft(), 5, 5)
    _txt(p, r, f"{_mix(200, 365, f):.0f} × {_mix(150, 370, f):.0f}", BRANCO, 10)
    _leg(p, W, H, "tamanho da mesa e canto do zero")


# ---------- produção e plugins ----------
def c_frisos(p, t, W, H):
    f = _fase(t, .35, .85)
    n = 14
    p.setPen(QPen(MADEIRA, 10))
    a, q = -90 * f, P(28 + 34 * f, 76 + 26 * f)
    passo = 184 / n
    for i in range(n):
        b = a + 180 * f * i / n
        z = q + P(passo * math.cos(math.radians(b)), passo * math.sin(math.radians(b)))
        p.setPen(QPen(MADEIRA, 10))
        p.drawLine(q, z)
        if i:
            p.setPen(QPen(QUEIMADO, 2))
            s = P(-math.sin(math.radians(b)) * 5, math.cos(math.radians(b)) * 5)
            p.drawLine(q, q - s)
        q = z
    _leg(p, W, H, "risquinhos deixam o MDF dobrar")


def c_gabarito(modo):
    leg = {"criar": "a mesa vira um molde de casinhas", "encher": "uma cópia em cada casinha",
           "tirar": "o molde some, as peças ficam"}[modo]

    def cena(p, t, W, H):
        n = int(t * 10)
        for k in range(8):
            r = QRectF(28 + 48 * (k % 4), 20 + 50 * (k // 4), 40, 42)
            if modo == "encher" or (modo == "criar" and n > k) or (modo == "tirar" and t < .5):
                _vazio(p, CINZA, 1.2, True)
                p.drawRect(r)
            if modo == "tirar" or (modo == "encher" and n > k):
                _vazio(p)
                p.drawPath(fp.forma_pronta("Coração", _cx(r.center(), 26, 24)))
        _leg(p, W, H, leg)
    return cena


def c_variavel(legenda, salva=False, anda=1, nomes=("Ana", "Léo", "Bia")):
    def cena(p, t, W, H):
        k = min(2, int(t * 3))
        k = k if anda > 0 else 2 - k
        for i, s in enumerate(nomes):
            r = QRectF(14, 24 + 28 * i, 62, 24)
            _cheio(p, VERMELHO if i == k else QColor("#3a4757"))
            p.drawRect(r)
            _txt(p, r, s, BRANCO, 10)
        if salva:
            for i in range(k + 1):
                _folha(p, 104 + 40 * i, 26 + 12 * i, nomes[i], VERDE)
        else:
            _vazio(p, CINZA)
            p.drawRoundedRect(QRectF(98, 38, 122, 54), 10, 10)
            _txt(p, QRectF(98, 38, 122, 54), nomes[k], AZUL, 22)
        _leg(p, W, H, legenda)
    return cena


def c_sem_planilha(p, t, W, H):
    for i, s in enumerate(("Ana", "Léo", "Bia")):
        if t < .4:
            r = QRectF(14, 24 + 28 * i, 62, 24)
            _cheio(p, QColor("#3a4757"))
            p.drawRect(r)
            _txt(p, r, s, BRANCO, 10)
    _vazio(p, CINZA)
    p.drawRoundedRect(QRectF(98, 38, 122, 54), 10, 10)
    _txt(p, QRectF(98, 38, 122, 54), "Ana" if t < .4 else "{nome}", AZUL if t < .4 else CINZA, 20)
    _leg(p, W, H, "tira a planilha do projeto")


def _ao_contrario(cena):
    return lambda p, t, W, H: cena(p, 1 - t, W, H)


def c_metal(p, t, W, H):
    n = int(t * 14)
    for k in range(min(12, n)):
        _cheio(p, QColor.fromHsvF((k * .075 + .05) % 1, .75, .9))
        p.drawRect(QRectF(36 + 44 * (k % 4), 16 + 35 * (k // 4), 38, 30))
    _leg(p, W, H, "o calor do laser pinta o inox")


def c_copo(p, t, W, H):
    f = (t * 1.0) % 1
    corpo = QPainterPath(P(84, 20))
    corpo.lineTo(156, 20)
    corpo.lineTo(148, 116)
    corpo.lineTo(92, 116)
    corpo.closeSubpath()
    p.setPen(QPen(CINZA, 2))
    p.setBrush(QColor("#59657a"))
    p.drawPath(corpo)
    p.save()
    p.setClipPath(corpo)
    for k in range(-1, 3):
        _txt(p, QRectF(70 + 100 * (k - 1 + f), 50, 100, 34), "ANA ♥", AMARELO, 15)
    p.restore()
    _leg(p, W, H, "a arte dá a volta no copo")


def c_orcamento(p, t, W, H):
    itens = (("MDF", 6), ("Tinta", 3), ("Laser", 8), ("Trabalho", 13))
    tot = 0
    for i, (s, v) in enumerate(itens):
        if t * 6 > i + .5:
            tot += v
            _txt(p, QRectF(36, 12 + 22 * i, 100, 20), s, BRANCO, 10, Qt.AlignLeft | Qt.AlignVCenter)
            _txt(p, QRectF(110, 12 + 22 * i, 94, 20), f"R$ {v}", BRANCO, 10, Qt.AlignRight | Qt.AlignVCenter)
    p.setPen(QPen(CINZA, 1))
    p.drawLine(P(36, 102), P(204, 102))
    _txt(p, QRectF(36, 104, 168, 22), f"Custo R$ {tot}", VERDE, 12, Qt.AlignRight | Qt.AlignVCenter)
    _leg(p, W, H, "custo, preço e lucro (exemplo)")


def c_caixa3d(p, t, W, H):
    f = _fase(t, .25, .75)
    p.setPen(QPen(QUEIMADO, 2))
    p.setBrush(MADEIRA)
    d = 26 * (1 - f)
    frente = [P(70, 58), P(140, 58), P(140, 116), P(70, 116)]
    lado = [P(140, 58), P(176, 38), P(176, 94), P(140, 116)]
    topo = [P(70, 58), P(106, 38), P(176, 38), P(140, 58)]
    for pts, m in ((frente, P(-d, d * .3)), (lado, P(d, d * .2)), (topo, P(0, -d))):
        p.drawPolygon(QPolygonF([q + m for q in pts]))
    p.setPen(QPen(QUEIMADO, 4, Qt.DashLine))
    p.drawLine(P(140 - d * .5, 60), P(140 - d * .5, 114))
    _leg(p, W, H, "peças com dentes que se encaixam")


def c_biblioteca(p, t, W, H):
    _janela(p, QRectF(16, 14, 122, 104))
    nomes = ("Estrela de 5 pontas", "Coração", "Cruz", "Hexágono")
    for k, s in enumerate(nomes):
        _vazio(p, AZUL if k != 1 else VERMELHO)
        p.drawPath(fp.forma_pronta(s, QRectF(30 + 54 * (k % 2), 32 + 42 * (k // 2), 34, 32)))
    f = _fase(t, .35, .75)
    if f > 0:
        _vazio(p, VERMELHO, 2.5)
        p.drawPath(fp.forma_pronta("Coração", _cx(_pt(P(101, 48), P(190, 68), f), 34 + 22 * f, 32 + 22 * f)))
    _leg(p, W, H, "baixou, já cai na sua mesa")


def c_qr(p, t, W, H):
    n = 13
    for i in range(n):
        for j in range(n):
            canto = any(abs(i - a) <= 2 and abs(j - b) <= 2 for a, b in ((2, 2), (10, 2), (2, 10)))
            anel = any(max(abs(i - a), abs(j - b)) == 1 for a, b in ((2, 2), (10, 2), (2, 10)))
            on = (canto and not anel) or (not canto and (i * 7 + j * 5 + i * j) % 3 == 0)
            _cheio(p, ESCURO if on else BRANCO)
            if j <= t * 1.5 * n:
                p.drawRect(QRectF(68 + 8 * i, 14 + 8 * j, 8.4, 8.4))
    _leg(p, W, H, "link, Pix ou Wi-Fi no celular")


def c_barras(p, t, W, H):
    _cheio(p, BRANCO)
    p.drawRect(QRectF(50, 20, 140, 96))
    _cheio(p, ESCURO)
    x, k = 58, 0
    while x < 58 + 124 * _fase(t, .05, .7):
        w = 1 + (k * 5 + 3) % 4
        p.drawRect(QRectF(x, 28, w, 64))
        x += w + 2 + k % 2
        k += 1
    _txt(p, QRectF(50, 94, 140, 18), "7 891234 567895", ESCURO, 9)
    _leg(p, W, H, "código de produto EAN-13")


# ---------- barra de propriedades, texto, páginas e listas ----------
def _campo(p, s, y=8):
    _cheio(p, ESCURO)
    p.drawRect(QRectF(82, y, 76, 20))
    _txt(p, QRectF(82, y, 76, 20), s, BRANCO, 10)


def _medida(modo, legenda):
    """Peça mudando junto com o número do campo: x, y, w, h, wp, hp ou prop (largura e altura juntas)."""
    def cena(p, t, W, H):
        f = .5 - .5 * math.cos(2 * math.pi * t)
        r = QRectF(70, 48, 60, 44)
        if modo == "x":
            r.translate(80 * f - 30, 0)
        elif modo == "y":
            r.translate(0, 34 * f - 14)
        if modo in ("w", "wp", "prop"):
            r.setWidth(60 + 60 * f)
        if modo in ("h", "hp"):
            r.setHeight(34 + 38 * f)
        if modo == "prop":
            r.setHeight(r.width() * .62)
            r.moveTop(36)
        _vazio(p)
        p.drawRect(r)
        _sel(p, r)
        _campo(p, f"{100 + 100 * f:.0f} %" if modo in ("wp", "hp", "prop") else f"{20 + 40 * f:.1f} mm")
        _leg(p, W, H, legenda)
    return cena


def c_rot_campo(p, t, W, H):
    a = 90 * (.5 - .5 * math.cos(2 * math.pi * t))
    p.save()
    p.translate(120, 80)
    p.rotate(a)
    _vazio(p)
    p.drawRect(_cx(P(0, 0), 74, 36))
    p.restore()
    _campo(p, f"{a:.0f}°")
    _leg(p, W, H, "gira no sentido do relógio")


def c_tamanho(p, t, W, H):
    f = _fase(t, .2, .75)
    r = QRectF(60, 28, 60 + 60 * f, 40 + 40 * f)
    _vazio(p)
    p.drawRect(r)
    _sel(p, r)
    _cheio(p, BRANCO)
    for q in (r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight()):
        p.drawRect(_cx(q, 7, 7))
    _cursor(p, r.right(), r.bottom(), .2 < t < .75)
    _leg(p, W, H, "puxe pela alça do canto")


def c_referencia(p, t, W, H):
    k = int(t * 3) % 3
    fx, fy = ((0, 0), (.5, .5), (1, 1))[k]
    f = _fase(t * 3 - k, .15, .8)
    w, h = 60 + 46 * f, 40 + 30 * f
    r = QRectF(90 - (w - 60) * fx, 46 - (h - 40) * fy, w, h)
    _vazio(p)
    p.drawRect(r)
    for i in range(9):
        q = P(r.x() + r.width() * (i % 3) / 2, r.y() + r.height() * (i // 3) / 2)
        _cheio(p, VERMELHO if (i % 3 / 2, i // 3 / 2) == (fx, fy) else CINZA)
        p.drawEllipse(q, 4, 4)
    _leg(p, W, H, "o ponto vermelho fica parado")


def c_lados(p, t, W, H):
    n = 3 + int(t * 6)
    p.save()
    p.translate(120, 76)
    _vazio(p)
    p.drawPolygon(QPolygonF([P(42 * math.sin(2 * math.pi * i / n), -42 * math.cos(2 * math.pi * i / n)) for i in range(n)]))
    p.restore()
    _campo(p, f"{n} lados")
    _leg(p, W, H, "escolha antes de desenhar")


def c_raio(p, t, W, H):
    r = 30 * (.5 - .5 * math.cos(2 * math.pi * t))
    _vazio(p)
    p.drawRoundedRect(QRectF(66, 40, 108, 74), r, r)
    _campo(p, f"R {r / 2:.1f}")
    _leg(p, W, H, "cantos mais ou menos redondos")


def _estilo(muda, legenda):
    """Texto antes e depois; muda(fonte, texto, ligado) -> (texto, caminho opcional)."""
    def cena(p, t, W, H):
        on = t > .45
        f = QFont("Segoe UI", 34)
        s = muda(f, on)
        c = QPainterPath()
        c.addText(P(0, 0), f, s)
        c.translate(120 - c.boundingRect().center().x(), 84)
        _vazio(p, AZUL if on else CINZA)
        p.drawPath(c)
        _leg(p, W, H, legenda if on else "antes")
    return cena


def _m_negrito(f, on):
    f.setBold(on)
    return "Ana"


def _m_italico(f, on):
    f.setItalic(on)
    return "Ana"


def _m_fonte(f, on):
    f.setFamily("Georgia" if on else "Segoe UI")
    return "Ana"


def _m_altura(f, on):
    f.setPointSize(44 if on else 22)
    return "Ana"


def c_fonte_nova(p, t, W, H):
    f = _fase(t, .1, .5)
    _folha(p, _mix(14, 60, f), 42, ".ttf", VERDE)
    if t > .5:
        c = QPainterPath()
        c.addText(P(124, 92), QFont("Georgia", 36, QFont.Bold), "Aa")
        _vazio(p)
        p.drawPath(c)
    _leg(p, W, H, "a letra nova já aparece na lista")


def c_soldado(p, t, W, H):
    a, b = _elip(QRectF(62, 38, 66, 66)), _elip(QRectF(112, 38, 66, 66))
    _vazio(p, AZUL if t > .45 else CINZA, 2.5)
    if t > .45:
        p.drawPath(a.united(b).simplified())
    else:
        p.drawPath(a)
        p.drawPath(b)
    _leg(p, W, H, "letras fundidas num contorno só" if t > .45 else "letras que se cruzam: corta por dentro")


def c_alinha_texto(p, t, W, H):
    k = int(t * 3) % 3
    for i, w in enumerate((110, 60, 84)):
        _cheio(p, AZUL)
        p.drawRect(QRectF((60, 120 - w / 2, 180 - w)[k], 36 + 26 * i, w, 14))
    _leg(p, W, H, ("esquerda", "centro", "direita")[k])


def c_entrelinha(p, t, W, H):
    d = _mix(18, 34, .5 - .5 * math.cos(2 * math.pi * t))
    for i, w in enumerate((110, 80, 96)):
        _cheio(p, AZUL)
        p.drawRect(QRectF(66, 24 + d * i, w, 12))
    _leg(p, W, H, "espaço entre as linhas")


def c_paleta(p, t, W, H):
    k = t > .5
    for i, cor in enumerate((AZUL, VERMELHO, VERDE)):
        _cheio(p, cor)
        p.drawRect(QRectF(66 + 38 * i, 98, 32, 20))
    _vazio(p, VERMELHO if k else AZUL, 2.5)
    r = QRectF(86, 24, 68, 48)
    p.drawRect(r)
    _sel(p, r)
    _cursor(p, _mix(190, 116, _fase(t, .1, .45)), 108, .45 < t < .6)
    _leg(p, W, H, "cada cor = um jeito de cortar ou gravar")


def c_paginas(modo):
    leg = {"nova": "uma folha nova, vazia", "copia": "uma folha igual a esta", "tira": "apaga a folha aberta",
           "feita": "marca o que já foi cortado", "limpa": "todas prontas para cortar de novo"}[modo]

    def cena(p, t, W, H):
        ok = t > .45
        abas = 2 + (ok and modo in ("nova", "copia")) - (ok and modo == "tira")
        aberta = abas - 1
        for i in range(abas):
            r = QRectF(30 + 62 * i, 18, 58, 22)
            _cheio(p, VERMELHO if i == aberta else QColor("#3a4757"))
            p.drawRect(r)
            visto = (modo == "feita" and ok and i == 1) or (modo == "limpa" and not ok)
            _txt(p, r, ("✓ " if visto else "") + f"Pág. {i + 1}", BRANCO, 9)
        p.setPen(QPen(CINZA, 1))
        p.setBrush(ESCURO)
        p.drawRect(QRectF(30, 40, 180, 82))
        if not (modo == "nova" and ok):
            _desenho(p, QRectF(60, 36, 120, 90), AZUL if aberta != 0 else VERDE)
        _leg(p, W, H, leg)
    return cena


def _camadas(modo, legenda):
    """Lista de camadas com as três marcas (saída, visível, ar) mudando de uma vez."""
    def cena(p, t, W, H):
        depois = t > .5
        for i, cor in enumerate((AZUL, VERMELHO, VERDE)):
            y = 26 + 30 * i
            antes = i != 1
            on = {"liga": True, "desliga": False, "so_esta": i == 1, "inverte": not antes}[modo] if depois else antes
            _cheio(p, QColor("#3a4757"))
            p.drawRect(QRectF(46, y, 148, 24))
            _cheio(p, cor)
            p.drawRect(QRectF(50, y + 4, 16, 16))
            _txt(p, QRectF(74, y, 60, 24), f"C0{i}", BRANCO, 10, Qt.AlignLeft | Qt.AlignVCenter)
            _cheio(p, VERDE if on else QColor("#1d2026"))
            p.drawRoundedRect(QRectF(158, y + 5, 26, 14), 7, 7)
            _cheio(p, BRANCO)
            p.drawEllipse(P(177 if on else 165, y + 12), 5.5, 5.5)
        _leg(p, W, H, legenda)
    return cena


def c_editar(tira):
    def cena(p, t, W, H):
        for i, s in enumerate(("630 · 85 % · 2×", "1500 · 60 % · 1×")):
            some = tira and i == 1 and t > .5
            r = QRectF(40, 34 + 36 * i, 160, 28)
            if some:
                continue
            _cheio(p, VERMELHO if i == 1 else QColor("#3a4757"))
            p.drawRect(r)
            _txt(p, r, "1200 · 60 % · 1×" if i == 1 and t > .5 else s, BRANCO, 11)
        _leg(p, W, H, "tira da lista" if tira else "muda os valores do escolhido")
    return cena


def c_lista_objetos(p, t, W, H):
    k = int(t * 3) % 3
    for i, s in enumerate(("Tampa", "Furo", "Nome")):
        r = QRectF(16, 24 + 28 * i, 76, 24)
        _cheio(p, VERMELHO if i == k else QColor("#3a4757"))
        p.drawRect(r)
        _txt(p, r, s, BRANCO, 10)
    formas = (QRectF(112, 26, 108, 84), QRectF(188, 36, 20, 20), QRectF(124, 78, 60, 22))
    for i, r in enumerate(formas):
        _vazio(p, AZUL)
        p.drawEllipse(r) if i == 1 else p.drawRect(r)
    _sel(p, formas[k])
    _leg(p, W, H, "clique na lista, seleciona na mesa")


def c_passo(p, t, W, H):
    k = int(t * 3) % 3
    d = (14, 50, 120)[k]
    f = _fase(t * 3 - k, .1, .7)
    _mesa(p)
    _laser(p, P(50 + d * f, 96), False)
    _txt(p, QRectF(20, 18, 200, 20), ("0,1 mm", "1 mm", "10 mm")[k] + " por clique", BRANCO, 11)
    _leg(p, W, H, "quanto anda a cada seta")


def c_inicio(p, t, W, H):
    k = int(t * 2) % 2
    _mesa(p)
    _laser(p, P(118, 92), False)
    r = QRectF(118, 48, 60, 44) if k else QRectF(20, 80, 60, 44)
    _vazio(p)
    p.drawRect(r)
    _cheio(p, AMARELO)
    p.drawEllipse(r.bottomLeft(), 5, 5)
    _leg(p, W, H, "a partir de onde está o cabeçote" if k else "a partir do canto 0,0 da mesa")


def c_laser_ligado(p, t, W, H):
    _mesa(p)
    x = _mix(60, 180, t)
    p.setPen(QPen(QUEIMADO, 4))
    p.drawLine(P(60, 92), P(x, 92))
    _laser(p, P(x, 92))
    _leg(p, W, H, "aceso até desligar: QUEIMA. Use óculos")


def c_velocidade_jog(p, t, W, H):
    _mesa(p)
    for y, v in ((62, .45), (108, 1.0)):
        _laser(p, P(40 + 150 * min(1, t * 1.2 * v), y), False)
    _leg(p, W, H, "em cima: devagar · embaixo: rápido")


def _op_cortador(a, b):
    return [a.subtracted(b), a.intersected(b)]


_espelha_h = _transf(lambda f: QTransform.fromScale(1 - 2 * f, 1), "esquerda vira direita", (120, 14, 120, 118))
_espelha_v = _transf(lambda f: QTransform.fromScale(1, 1 - 2 * f), "de cabeça para baixo", (60, 66, 180, 66))


def _espelha_linha(f):
    r = QTransform().rotate(-45)
    return r.inverted()[0] * QTransform.fromScale(1, 1 - 2 * f) * r


_SELECAO = "Trabalha com o que está selecionado na mesa."
SAIDA = "Saída ligada = a camada vai para o laser."
_ROT = "Rotativo: grava em copos e cilindros girando a peça."

# nome do comando -> (cena, frase; None = a dica que o comando já tem)
TABELA = {
    # Arquivo
    "Novo": (c_novo, "Começa um projeto vazio."),
    "Abrir": (_entra(".rbl", "abre um projeto salvo", VERMELHO), "Abre um projeto do RedBlack."),
    "Salvar": (c_salvar, "Guarda desenho, camadas, páginas e notas no arquivo .rbl."),
    "Salvar como": (c_salvar, "Guarda uma cópia com outro nome ou em outra pasta."),
    "Importar": (_entra("SVG"), "Traz SVG, DXF, PLT, PDF, AI ou fotos PNG/JPG para a mesa."),
    "Exportar G-code": (_sai("GCODE", "o caminho do laser num arquivo"), None),
    "Exportar G-code em lote (texto variável)": (c_variavel("um arquivo para cada nome", True),
                                                 "Gera um G-code por linha da planilha."),
    "Exportar vetores do projeto (SVG)": (_sai("SVG", "abre em outros programas"), "Salva todo o desenho em SVG."),
    "Exportar vetores selecionados (SVG)": (_sai("SVG", "só o que está selecionado"), "Salva a seleção em SVG."),
    "Exportar vetores do projeto (DXF)": (_sai("DXF", "para CAD e outras máquinas"), "Salva todo o desenho em DXF."),
    "Imprimir (somente preto)": (c_imprimir(False), "Papel em tamanho real para conferir a peça antes de cortar."),
    "Imprimir (com as cores das camadas)": (c_imprimir(True), "Papel em tamanho real, com a cor de cada camada."),
    "Mostrar notas": (c_notas, "Anotações guardadas junto com o projeto."),
    "Salvar como modelo": (_sai("modelo", "para começar outros iguais", AZUL), "O projeto vira ponto de partida de novos."),
    "Exportar preferências": (_sai("CFG", "leve seu jeito para outro PC", AZUL), "Salva suas configurações num arquivo."),
    "Importar preferências": (_entra("CFG", "seu jeito de volta"), "Carrega as configurações de um arquivo."),
    "Sair": (c_salvar, "Fecha o programa; se faltar salvar, ele pergunta."),
    # Editar
    "Desfazer": (c_desfazer(False), "Volta a última mudança (Ctrl+Z)."),
    "Refazer": (c_desfazer(True), "Faz de novo o que foi desfeito (Ctrl+Y)."),
    "Histórico de anulações": (c_historico, "Lista de tudo o que foi feito, para voltar vários passos."),
    "Recortar": (c_copiar("recortar"), _SELECAO), "Copiar": (c_copiar("copiar"), _SELECAO),
    "Colar": (c_copiar("colar"), "Coloca na mesa o que foi copiado, até de outros programas."),
    "Colar no lugar": (c_copiar("lugar"), "Bom para passar peças de uma página para outra."),
    "Duplicar": (c_copiar("duplicar"), None), "Excluir": (c_copiar("excluir"), _SELECAO),
    "Renomear objeto": (c_nome, "Dá um nome à peça na lista de objetos."),
    "Selecionar tudo": (_selecionar(range(6), "tudo selecionado (Ctrl+A)"), "Seleciona todos os objetos da página."),
    "Inverter seleção": (_selecionar((0, 2, 4, 5), "troca: marcado ↔ não marcado"),
                         "O que estava fora passa a ser a seleção."),
    "Abertas": (_selecionar((0, 5), "linhas que não fecham"), "Acha contornos abertos, que não preenchem nem soltam a peça."),
    "Abertas em camada de preenchimento": (_selecionar((0, 5), "essas não vão preencher direito"),
                                           "Linhas abertas em camada de preenchimento falham na gravação."),
    "Todas da camada atual": (_selecionar((3, 4, 5), "todas da mesma cor"), "Seleciona tudo da camada escolhida."),
    "Contidas na seleção": (_selecionar((4,), "o que está dentro"), "Seleciona as formas dentro da forma selecionada."),
    "Menores do que a seleção": (_selecionar((2, 4), "as pequenas"), "Acha restinhos e formas miúdas."),
    "Círculos": (_selecionar((2,), "só os redondos"), "Bom para achar todos os furos."),
    "Editar texto": (c_texto_edita, "Muda as palavras, a fonte e o tamanho."),
    "Converter em curvas": (c_curvas, None),
    "Converter em bitmap": (c_bitmap, "Transforma o desenho em imagem para gravar como foto."),
    "Traçar imagem": (c_tracar, "Cria linhas de corte a partir de uma imagem."),
    "Ajustar imagem": (_ajuste(lambda l, k, i, j: (l - .5) * (.5 + 1.8 * k) + .5, "contraste e brilho na hora"),
                       "Clareia, escurece e dá contraste, com prévia."),
    "Recortar imagem pela forma": (c_recortar_img, "Selecione a imagem e uma forma fechada por cima."),
    "Salvar bitmap processado": (_sai("PNG", "a imagem como o laser vê"), "Salva a imagem já com o pontilhado."),
    "Aplicar caminho ao texto": (c_texto_caminho, "Selecione o texto e a curva."),
    "Fechar caminho": (DEMOS["fechar"], None),
    "Fechar caminhos com tolerância": (c_fechar_tol, "Fecha de uma vez vários contornos com pequenos vãos."),
    "Associar formas selecionadas (juntar pontas)": (DEMOS["juntar"], None),
    "Otimizar formas selecionadas": (DEMOS["otimizar"], None),
    "Eliminar duplicados": (DEMOS["duplicados"], None),
    "Inverter direção da forma": (DEMOS["inverter"], None),
    "Configurações": (c_config, "Preferências do programa."),
    "Teclas de atalho": (c_teclas, "Veja e troque os atalhos do teclado."),
    # Ferramentas
    "Selecionar": (DEMOS["select"], "Clique para escolher, arraste para mover."), "Editar nós": (DEMOS["node"], None), "Desenhar linhas": (DEMOS["pen"], None),
    "Retângulo": (DEMOS["rect"], None), "Elipse": (DEMOS["ellipse"], None), "Polígono": (DEMOS["polygon"], None),
    "Estrela": (DEMOS["star"], None), "Texto": (DEMOS["text"], "Clique na mesa e digite."), "Medir": (DEMOS["measure"], None),
    "Aparar formas": (DEMOS["trim"], None), "Bolear (arredondar cantos)": (DEMOS["bolear"], None),
    "Mover a vista": (DEMOS["pan"], None),
    "Ver peças cortadas em MDF (renderizar)": (c_mdf, None),
    "Forma com medidas exatas": (c_medidas_exatas, None),
    "Deslocar formas": (_paralelo(True, "linha paralela, para fora ou dentro"), None),
    "Formas de solda": (_bool(lambda a, b: [a.united(b).simplified()], "um contorno só, sem linha no meio"), None),
    "União booleana": (_bool(lambda a, b: [a.united(b).simplified()], "as duas somadas"), None),
    "Subtrair (booleana)": (_bool(lambda a, b: [a.subtracted(b)], "a primeira menos a segunda"), None),
    "Interseção booleana": (_bool(lambda a, b: [a.intersected(b)], "só onde as duas se tocam"), None),
    "Cortar formas (cortador)": (_bool(_op_cortador, "cortada em pedaços"), None),
    "Soldar macho (dente para fora)": (DEMOS["solda_macho"], None),
    "Soldar fêmea (rasgo para dentro)": (DEMOS["solda_femea"], None),
    "Encaixe em cantos e pontos": (c_ima, None), "Mostrar medidas": (c_mostra_medidas, None),
    "Mostrar grade": (c_grade, None), "Câmera (webcam) para posicionar": (c_camera, None),
    "Controle pelo celular": (c_celular, None),
    "Criar código QR": (c_qr, "Digite um link ou texto; sai pronto para gravar."),
    "Criar código de barras EAN-13": (c_barras, "Digite os números; o último é calculado sozinho."),
    **{n: (_pronta(n), "Escolha e arraste na mesa no tamanho que quiser.") for n in fp.CATALOGO},
    # Plugins
    "Plano de corte (lista de materiais)": (_nesting(False), None), "Colorir metal com laser": (c_metal, None),
    "Cilindros e copos (cálculo da gravação)": (c_copo, None), "Orçamento (custo, preço e lucro)": (c_orcamento, None),
    "Gerador de caixas": (c_caixa3d, None), "Biblioteca de modelos (sites grátis)": (c_biblioteca, None),
    "Recibo de compra": (c_orcamento, "Some os itens da compra e imprima o recibo na térmica de 58 mm."),
    "Etiquetas de produto": (c_barras, "Nome, preço e código de barras ou QR, impressos na térmica de 58 mm."),
    # Organizar
    "Arredondar cantos": (DEMOS["bolear"], None),
    "Contorno elástico da seleção": (c_elastico, "Cria um contorno único em volta de todas as peças."),
    "Disposição automática na mesa": (_nesting(False), None), "Organizar em todas as chapas": (_nesting(True), None),
    "Redimensionar slots": (c_slots, None), "Contorno retangular ao redor": (c_em_volta, None),
    "Encaixar na caixa": (c_encaixar, None),
    "Alinhar à esquerda": (_alinhar("x", -1, "todas na linha da esquerda"), "Selecione 2 ou mais peças."),
    "Alinhar centros na horizontal": (_alinhar("x", 0, "centros na mesma linha em pé"), "Selecione 2 ou mais peças."),
    "Alinhar à direita": (_alinhar("x", 1, "todas na linha da direita"), "Selecione 2 ou mais peças."),
    "Alinhar ao topo": (_alinhar("y", -1, "todas na linha de cima"), "Selecione 2 ou mais peças."),
    "Alinhar centros na vertical": (_alinhar("y", 0, "centros na mesma linha deitada"), "Selecione 2 ou mais peças."),
    "Alinhar à base": (_alinhar("y", 1, "todas na linha de baixo"), "Selecione 2 ou mais peças."),
    "Alinhar centros (H e V)": (_mover([P(120, 66)] * 3, "uma no meio da outra", (120, 10, 120, 124)),
                                "Centraliza as peças umas nas outras."),
    "Distribuir na horizontal": (_iguais(((40, 65), (80, 65), (200, 65)), ((40, 65), (120, 65), (200, 65)),
                                         "centros com a mesma distância"), "Selecione 3 ou mais peças."),
    "Distribuir na vertical": (_iguais(((120, 24), (120, 58), (120, 112)), ((120, 24), (120, 68), (120, 112)),
                                       "centros com a mesma distância", (40, 24)), "Selecione 3 ou mais peças."),
    "Distribuir espaçado na horizontal": (_iguais(((48, 65), (105, 65), (205, 65)), ((48, 65), (130, 65), (205, 65)),
                                                  "vãos iguais entre as peças", ((56, 30), (30, 40), (30, 30))),
                                          "Selecione 3 ou mais peças, até de tamanhos diferentes."),
    "Distribuir espaçado na vertical": (_iguais(((120, 26), (120, 58), (120, 114)), ((120, 26), (120, 78), (120, 114)),
                                                "vãos iguais entre as peças", ((50, 36), (50, 16), (50, 16))),
                                        "Selecione 3 ou mais peças, até de tamanhos diferentes."),
    "Mesma largura (do 1º clicado)": (_iguais(((60, 28), (60, 68), (60, 108)), ((60, 28), (60, 68), (60, 108)),
                                              "todas com a largura da azul", ((76, 26), (30, 26), (50, 26)),
                                              ((76, 26),) * 3), "A primeira peça clicada dá a medida."),
    "Mesma altura (do 1º clicado)": (_iguais(((50, 68), (120, 68), (190, 68)), ((50, 68), (120, 68), (190, 68)),
                                             "todas com a altura da azul", ((40, 84), (40, 30), (40, 54)),
                                             ((40, 84),) * 3), "A primeira peça clicada dá a medida."),
    "Reunir em H (encostar lado a lado)": (_iguais(((40, 65), (112, 65), (200, 65)), ((85, 65), (115, 65), (145, 65)),
                                                   "lado a lado, sem vão"), "Encosta as peças na horizontal."),
    "Reunir em V (encostar um sobre o outro)": (_iguais(((120, 22), (120, 66), (120, 112)),
                                                        ((120, 42), (120, 66), (120, 90)), "empilhadas, sem vão",
                                                        (44, 24)), "Encosta as peças na vertical."),
    "Espelhar na horizontal": (_espelha_h, _SELECAO), "Espelhar na vertical": (_espelha_v, _SELECAO),
    "Girar 90° horário": (_transf(lambda f: QTransform().rotate(90 * f), "um quarto de volta ↻"), _SELECAO),
    "Girar 90° anti-horário": (_transf(lambda f: QTransform().rotate(-90 * f), "um quarto de volta ↺"), _SELECAO),
    "Espelhar ao longo da linha": (_transf(_espelha_linha, "a linha é o espelho", (70, 116, 170, 16)), None),
    "Cisalhar": (_transf(lambda f: QTransform().shear(-.55 * f, 0), "inclina, como letra itálica"), _SELECAO),
    "Dimensionar/rotacionar por dois pontos": (c_dois_pontos, None),
    "Agrupar": (c_grupo("agrupar"), "Junta as peças selecionadas (Ctrl+G)."),
    "Autoagrupar (o que está dentro vai junto)": (c_grupo("auto"), "Furos e textos ficam presos à peça que os contém."),
    "Desagrupar / separar": (c_grupo("desagrupar"), None),
    "Subir na ordem de corte": (_lista(2, 1, "corta uma posição antes"), "A ordem em que o laser faz as peças."),
    "Descer na ordem de corte": (_lista(1, 2, "corta uma posição depois"), "A ordem em que o laser faz as peças."),
    "Cortar primeiro": (_lista(3, 0, "vai para o começo da fila"), "Bom para furos: corte antes do contorno."),
    "Cortar por último": (_lista(0, 3, "vai para o fim da fila"), "Bom para o contorno que solta a peça."),
    "Matriz em grade": (c_matriz(False), "Repete a seleção em linhas e colunas."),
    "Matriz circular": (c_matriz(True), "Repete a seleção em volta de um centro."),
    "Copiar ao longo do caminho": (c_copiar_caminho, "Selecione a peça e a linha que ela vai seguir."),
    "Prender à âncora": (c_ancora(True), None), "Soltar da âncora": (c_ancora(False), "Desfaz a ligação com a âncora."),
    "Bloquear formas selecionadas": (c_cadeado(True), "Evita mover sem querer."),
    "Desbloquear formas selecionadas": (c_cadeado(False), "Libera as formas travadas."),
    "À esquerda": (_para(0, .5, "encosta do lado esquerdo", True), "Encosta a seleção na peça vizinha."),
    "À direita": (_para(1, .5, "encosta do lado direito", True), "Encosta a seleção na peça vizinha."),
    "Em cima": (_para(.5, 0, "encosta por cima", True), "Encosta a seleção na peça vizinha."),
    "Embaixo": (_para(.5, 1, "encosta por baixo", True), "Encosta a seleção na peça vizinha."),
    **{n: (_para(x, y, n[0].lower() + n[1:]), "Leva a seleção para esse ponto da mesa.") for n, x, y in (
        ("Canto superior esquerdo", 0, 0), ("Centro em cima", .5, 0), ("Canto superior direito", 1, 0),
        ("Centro à esquerda", 0, .5), ("Centro da página", .5, .5), ("Centro à direita", 1, .5),
        ("Canto inferior esquerdo", 0, 1), ("Centro embaixo", .5, 1), ("Canto inferior direito", 1, 1))},
    # Produção
    "Frisos para dobra": (c_frisos, None), "Gabarito na mesa": (c_gabarito("criar"), None),
    "Preencher gabarito com a seleção": (c_gabarito("encher"), None),
    "Remover gabarito": (c_gabarito("tirar"), "Tira a grade de casinhas da mesa."),
    "Próxima mesa (avançar texto variável)": (c_variavel("os próximos nomes da planilha"),
                                              "Troca os textos variáveis pelos da próxima mesa."),
    # Laser
    "Conectar ao equipamento": (c_conectar, "Use o botão Conectar do painel Máquina."),
    "Enquadrar": (c_enquadrar(False), "O cabeçote contorna a área do trabalho antes de cortar. Fica no painel Máquina."),
    "Ir para origem": (c_origem, "Leva o cabeçote ao zero, com o laser apagado. Fica no painel Máquina."),
    "Iniciar trabalho": (_trabalho("iniciar", "o laser segue o desenho"), "Fica no painel Máquina."),
    "Iniciar": (_trabalho("iniciar", "o laser segue o desenho"), "Envia o trabalho. Óculos no rosto e olho na máquina!"),
    "Pausar": (_trabalho("pausar", "para com o laser apagado e depois segue"), "Dá para continuar do mesmo ponto."),
    "Parar": (_trabalho("parar", "encerra e apaga o laser"), "Cancela o trabalho na hora."),
    "Prévia do percurso": (c_previa, "Mostra na tela o caminho do laser, a ordem e o tempo."),
    "Matriz de testes de materiais": (c_teste_mat(False), None), "Matriz de testes": (c_teste_mat(False), None),
    "Teste de precisão (escala e esquadro)": (c_precisao, None), "Compensação do eixo X": (c_xy, None),
    "Compensação do eixo X ligada": (c_xy, None), "Salvar material do quadrado escolhido": (c_teste_mat(True), None),
    "Salvar do quadrado escolhido": (c_teste_mat(True), "Clique no melhor quadrado da matriz e salve como material."),
    "Configuração do rotativo": (_rotativo("a peça gira embaixo do laser"), _ROT),
    "Desligar rotativo": (c_mesa_config, "Volta a usar a mesa plana normal."),
    "Rotativo: liberar GRBL ($20=0)": (_rotativo("gira sem limite de curso"), None),
    "Rotativo: CALIBRAR — girar uma volta da peça (sem laser)": (
        _rotativo("o risco tem que voltar ao mesmo lugar", lambda f: f"{f:.2f} volta"), None),
    "Rotativo: teste 1 — volta completa": (_rotativo("as duas linhas têm que se encontrar", lambda f: f"{f * 360:.0f}°"), None),
    "Rotativo: teste 2 — medidas e escorregamento": (_rotativo("mede e vê se a peça escorrega", lambda f: "20 mm", .5), None),
    "Rotativo: corrigir mm por rotação pelo teste 1": (_rotativo("acerta a conta pelo que você mediu"),
                                                       "Digite a medida do teste 1 e o programa corrige."),
    "Rotativo: religar limite de curso ($20=1)": (c_mesa_config, "Volta a proteger o fim da mesa. Use ao tirar o rotativo."),
    "Configurações da máquina": (c_mesa_config, None),
    # Janela e ajuda
    "Aproximar": (_zoom(.8, 1.8, "mais perto"), "Também com a roda do mouse."),
    "Afastar": (_zoom(1.8, .8, "mais longe"), "Também com a roda do mouse."),
    "Ajustar à mesa": (_zoom(2.4, 1, "a mesa inteira na tela"), "Mostra a mesa toda (Ctrl+0)."),
    "Ajustar à seleção": (_zoom(.7, 1.9, "a seleção enche a tela"), "Aproxima no que está selecionado."),
    **{n: (_painel(n), "Mostra ou esconde este painel.") for n in ("Camadas", "Máquina", "Objetos", "Materiais", "Texto variável")},
    **{n: (_painel(n, "c"), "Mostra ou esconde esta barra.") for n in ("Principal", "Propriedades do objeto", "Ferramentas",
                                                                       "Paleta de camadas")},
    "Restaurar layout padrão": (c_layout, "Sumiu um painel? Tudo volta ao lugar."),
    "Pesquisar comando": (c_pesquisa, "Acha qualquer função pelo nome."),
    "Sobre o RedBlack Laser": (c_sobre, "Versão instalada e créditos."),
    # botão direito
    "Abrir grupo (editar as peças)": (c_grupo("desagrupar", "mexa numa peça; o grupo continua"),
                                      "Edita as peças sem desfazer o grupo."),
    "Fechar grupo": (c_grupo("agrupar", "volta a ser um só"), "Termina a edição do grupo."),
    # painéis
    "📂 Abrir grupo": (c_grupo("desagrupar", "mexa numa peça; o grupo continua"),
                                      "Edita as peças sem desfazer o grupo."),
    "📁 Fechar grupo": (c_grupo("agrupar", "volta a ser um só"), "Termina a edição do grupo."),
    "▲ Subir": (_lista(2, 1, "sai antes"), None), "▼ Descer": (_lista(1, 2, "sai depois"), None),
    "⤒ Primeiro": (_lista(3, 0, "vai para o começo"), None), "⤓ Último": (_lista(0, 3, "vai para o fim"), None),
    "Aplicar à camada": (c_material, "Usa a velocidade, a força e as passadas do material."),
    "Salvar camada como material": (c_material, "Guarda os valores que deram certo para usar de novo."),
    "Carregar planilha CSV": (_entra("CSV", "uma linha para cada peça", VERDE), None),
    "+ Campo": (c_variavel("um nome diferente em cada peça"), None),
    "◀ Anterior": (c_variavel("volta um nome", anda=-1), "Linha de antes na planilha."),
    "Próxima ▶": (c_variavel("o próximo nome"), "Linha seguinte da planilha."),
    "Avançar (próxima peça)": (c_variavel("o próximo nome"), None),
    "▶ Simular": (c_previa, "Passa o corte na tela, sem ligar a máquina."), "Mostrar deslocamentos": (c_previa, "Linhas do laser apagado indo de um corte ao outro."),
    "Conectar": (c_conectar, "Conectar só lê o estado; nada se mexe."),
    "Procurar portas": (c_conectar, "Acha a porta USB onde a máquina está ligada."),
    "Salvar relatório da máquina": (c_relatorio, None),
    "🔓 Liberar controle da máquina": (c_liberar, "Só depois disso o programa pode mover e cortar."),
    "Referenciar (home)": (c_home, None), "Contorno das peças": (c_contorno, None),
    "Definir origem": (c_def_origem(False), None), "Zerar origem": (c_def_origem(True), None),
    "Desbloquear ($X)": (c_alarme, None), "💡 Mira (luz fraca)": (c_mira, None),
    "✋ Soltar motores": (c_soltar, None), "↻ Retomar interrompido": (_trabalho("retomar", "continua de onde parou"), None),
    "▶ Iniciar a partir de": (_trabalho("de", "pula o começo do trabalho"), None),
    "Referenciar ao liberar o controle": (c_home, None),
    "Referenciar de novo a cada 10 min no trabalho": (c_reref, None),
    "Ar forte no trabalho todo": (c_ar, None), "Air assist": (c_ar, "Liga o sopro de ar no bico, que limpa a fumaça do corte."), "Air assist nesta camada": (c_ar, None),
    "Só o que está selecionado": (c_so_selecao, None), "Sons": (c_som, None),
    "Enquadrar com laser fraco": (c_enquadrar(True), None),
    # barra de propriedades, de texto e de baixo
    "X": (_medida("x", "para o lado"), "Posição da peça na mesa, da esquerda para a direita."),
    "Y": (_medida("y", "para cima e para baixo"), "Posição da peça na mesa, na vertical."),
    "Largura": (_medida("w", "largura exata em mm"), "Digite a medida e tecle Enter."),
    "Altura": (_medida("h", "altura exata em mm"), "Digite a medida e tecle Enter."),
    "Escala L": (_medida("wp", "largura em %"), None), "Escala A": (_medida("hp", "altura em %"), None),
    "Girar": (c_rot_campo, None),
    "Manter proporção": (_medida("prop", "largura e altura mudam juntas"), "Evita deformar a peça ao mudar o tamanho."),
    "Ponto de referência": (c_referencia, "De onde as medidas X/Y valem e o que fica parado ao girar ou esticar."),
    "Lados do polígono ou pontas da estrela": (c_lados, None),
    "Raio de canto": (c_raio, None), "Raio do bolear": (DEMOS["bolear"], None),
    "Mover": (DEMOS["select"], None), "Tamanho": (c_tamanho, None),
    "Fonte do texto": (_estilo(_m_fonte, "outra letra"), "Escolha a letra do texto."),
    "Adicionar fontes": (c_fonte_nova, None), "Altura do texto": (_estilo(_m_altura, "maior"), None),
    "Negrito": (_estilo(_m_negrito, "letra mais grossa"), "Engrossa a letra."),
    "Itálico": (_estilo(_m_italico, "letra inclinada"), "Inclina a letra."),
    "Maiúsculas": (_estilo(lambda f, on: "ANA" if on else "ana", "tudo em maiúsculas"), None),
    "Distorcer": (c_texto_caminho, None), "Soldado": (c_soldado, None),
    "Alinhamento do texto": (c_alinha_texto, "Alinha as linhas do texto entre si."),
    "Entrelinha": (c_entrelinha, None), "Camada da paleta": (c_paleta, None), "Nome": (c_nome, "Um nome para lembrar o que a camada faz."),
    "Tela de corte": (c_tela_corte, None), "Voltar para a edição": (c_layout, "Sai da tela de corte (F9). O trabalho continua."),
    # páginas e botão direito
    "Adicionar página": (c_paginas("nova"), "Cada página é uma chapa do mesmo projeto."),
    "Duplicar página": (c_paginas("copia"), "Copia a página com tudo o que tem nela."),
    "Excluir página": (c_paginas("tira"), "Dá para desfazer com Ctrl+Z."),
    "Feita (já cortada/gravada)": (c_paginas("feita"), "Marca a página para não cortar duas vezes."),
    "Renomear": (c_nome, "Dá um nome à página."),
    "Desmarcar todas (vai cortar de novo)": (c_paginas("limpa"), "Tira o ✓ de todas as páginas."),
    "Ativar a saída de todas as camadas": (_camadas("liga", "todas vão para o laser"), SAIDA),
    "Desativar a saída de todas": (_camadas("desliga", "nenhuma vai para o laser"), SAIDA),
    "Saída só nesta camada (desativar as outras)": (_camadas("so_esta", "só a escolhida vai para o laser"), SAIDA),
    "Inverter saídas": (_camadas("inverte", "ligada ↔ desligada"), SAIDA),
    "Mostrar todas as camadas": (_camadas("liga", "todas aparecem"), "Só muda a tela, não o corte."),
    "Ocultar todas, exceto esta": (_camadas("so_esta", "só a escolhida aparece"), "Só muda a tela, não o corte."),
    "Inverter camadas visíveis": (_camadas("inverte", "visível ↔ escondida"), "Só muda a tela, não o corte."),
    "Ligar air assist em todas": (_camadas("liga", "ar ligado em todas"), "O sopro limpa a fumaça do corte."),
    "Desligar air assist em todas": (_camadas("desliga", "ar desligado em todas"), "O sopro limpa a fumaça do corte."),
    "Inverter air assist": (_camadas("inverte", "ligado ↔ desligado"), "O sopro limpa a fumaça do corte."),
    # listas e campos dos painéis
    "Editar material": (c_editar(False), None), "Editar subcamada": (c_editar(False), None),
    "Remover subcamada": (c_editar(True), None), "Subcamadas": (c_subcamada, "Vários passes na mesma forma, na ordem da lista."),
    "Lista de objetos": (c_lista_objetos, None),
    "Lista de materiais": (c_material, "Escolha o material e use Aplicar à camada."),
    "Remover campos": (c_sem_planilha, "Os textos voltam a mostrar só o marcador, como {nome}."),
    "Exportar G-code em lote": (c_variavel("um arquivo para cada nome", True), None),
    "Linhas da planilha": (c_variavel("clique numa linha para ver na peça"), "Cada linha é uma peça."),
    "Número atual {n}": (c_variavel("número que muda em cada peça", nomes=("7", "8", "9")), "Onde o texto tem {n}, entra este número."),
    "Incremento": (c_variavel("sobe de 5 em 5, por exemplo", nomes=("5", "10", "15")), "Quanto o {n} aumenta de uma peça para a outra."),
    "Peças no lote": (_sai("GCODE", "quantos arquivos gerar", n=3), None),
    "Posição da simulação": (c_previa, "Arraste para ver qualquer momento do corte."),
    "Velocidade do deslocamento": (c_previa, "Usada só para calcular o tempo na prévia."),
    "Notas do projeto": (c_notas, "Anotações guardadas junto com o projeto."),
    "Porta": (c_conectar, "Entrada USB onde a máquina está ligada."),
    "Velocidade da porta": (c_conectar, None),
    "Desconectar": (_ao_contrario(c_conectar), "Solta a porta USB. A máquina fica livre para outro programa."),
    "🔒 Bloquear controle": (_ao_contrario(c_liberar), "O programa volta a só ler o estado, sem mover nada."),
    "Passo do movimento": (c_passo, "Distância que o cabeçote anda a cada clique nas setas."),
    "Velocidade do movimento": (c_velocidade_jog, "Rapidez do cabeçote quando você usa as setas. Laser apagado."),
    "Laser ligado": (c_laser_ligado, None), "Potência do laser ligado": (c_potencia, None),
    "Potência do laser ao enquadrar": (c_enquadrar(True), None), "Começar de": (c_inicio, None),
    "Retomar": (_trabalho("retomar", "continua de onde parou"), "Segue o trabalho pausado do mesmo ponto."),
    # camada (nomes dos campos)
    "Modo": (c_modo, "Como o laser trabalha esta camada."),
    "Velocidade": (c_velocidade, "Mais devagar corta mais fundo."),
    "Potência máx.": (c_potencia, "Força do laser. Não use 100 %: desgasta o diodo."),
    "Potência mín.": (c_pot_min, None), "Passadas": (c_passadas, "Quantas vezes o laser repete a mesma linha."),
    "Intervalo de linhas": (c_intervalo, "Distância entre as linhas da gravação."),
    "Kerf (largura do corte)": (c_kerf, None), "Ângulo de varredura": (c_angulo, None),
    "Incremento de ângulo por passada": (c_angulo_inc, "Com várias passadas, o fundo fica mais liso."),
    "Sobrevarredura": (c_sobrevarre, None),
    "Guias (pontes) por contorno": (c_guias, "Quantos pontinhos seguram a peça na chapa."),
    "Largura das guias": (c_guias, "Tamanho de cada pontinho que segura a peça."),
    "Sobrecorte": (c_sobrecorte, "O corte continua um pouco depois de fechar."),
    "Entrada do corte (lead-in)": (c_lead(False), None), "Saída do corte (lead-out)": (c_lead(True), None),
    "Perfuração: corta": (c_picote, None), "Perfuração: pula": (c_picote, None),
    "Limiar da imagem": (_ajuste(lambda l, k, i, j: 1.0 if l > .2 + .7 * k else 0.0, "o que vira preto"),
                         "Mais escuro que isso é gravado."),
    "Brilho da imagem": (_ajuste(lambda l, k, i, j: l - .4 + .8 * k, "mais claro ou mais escuro"), "Clareia ou escurece tudo."),
    "Contraste da imagem": (_ajuste(lambda l, k, i, j: (l - .5) * (.3 + 2.4 * k) + .5, "separa claro de escuro"),
                            "Aumenta a diferença entre claro e escuro."),
    "Gama da imagem": (_ajuste(lambda l, k, i, j: max(0, l) ** (2.2 - 1.8 * k), "só os tons do meio"), None),
    "Meio-tom: células por polegada": (c_meio_tom(False), None), "Meio-tom: ângulo": (c_meio_tom(True), None),
    "Modo da imagem": (c_modo_imagem, None),
    "↕ Varrer no eixo Y (linhas verticais)": (c_varre(True, True, "grava em pé, subindo e descendo"), None),
    "Varredura bidirecional (ida e volta)": (c_varre(False, True, "grava indo e voltando: mais rápido"), None),
    "Hachura cruzada (+90°)": (c_hachura, None),
    "Imagem em negativo (inverte claro e escuro)": (
        _ajuste(lambda l, k, i, j: l if i < 36 * (1 - k) else 1 - l, "claro vira escuro"), None),
    "Preencher todas as formas de uma vez": (c_juntas, None),
    "Flood Fill (só onde o desenho passa, como no LightBurn)": (c_flood, None),
    "+ Subcamada": (c_subcamada, None),
}
# botões só com ícone: pela dica que eles têm
JOG = {"Mover Y+": _jog(0, 1, "para trás na mesa"), "Mover Y−": _jog(0, -1, "para a frente na mesa"),
       "Mover X+": _jog(1, 0, "para a direita"), "Mover X−": _jog(-1, 0, "para a esquerda"),
       "Ir para a origem": c_origem}


def nome_limpo(texto):
    """Nome do comando sem atalho, reticências e enfeites do começo (📂 ▶ ● …)."""
    return re.sub(r"^[^\w+]+", "", texto.replace("&", "").split("\t")[0]).strip().rstrip("…").strip()


TABELA = {nome_limpo(k): v for k, v in TABELA.items()}


def buscar(texto, dica=""):
    """(cena, frase) do comando pelo nome; (None, "") se ele não tem animação."""
    achou = TABELA.get(nome_limpo(texto))
    if achou is None and not texto:
        achou = next(((c, "O laser fica apagado durante o movimento.") for k, c in JOG.items() if dica.startswith(k)),
                     None)
    if achou is None:
        return None, ""
    cena, frase = achou
    if frase is None:
        limpa = dica.replace("&", "").split("  —  clique e segure")[0]
        cabeca, _, resto = limpa.partition(" — ")
        frase = resto if resto and len(cabeca) < 40 else limpa
    return cena, frase[:1].upper() + frase[1:]
