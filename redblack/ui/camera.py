"""Câmera (webcam) para posicionar: a foto da mesa vira o fundo da área de desenho.

Calibrar: clicar na imagem os 4 cantos da área de trabalho, na ordem em que aparecem na tela do RedBlack
(1 cima-esquerda, 2 cima-direita, 3 baixo-direita, 4 baixo-esquerda). A imagem é endireitada por perspectiva
(QTransform.quadToQuad) para mm da mesa. Os cliques ficam salvos em 0..1 da imagem (não dependem da resolução).
shortcut: sem correção da distorção da lente (olho de peixe); se as bordas ficarem tortas, adicionar
calibração de lente com um tabuleiro de xadrez.

Webcam ligada em outro PC: lá marca "Compartilhar" (serve o último quadro em http://<ip>:8765/camera.jpg só
enquanto esta janela estiver aberta); aqui escolhe "Câmera de outro PC ou celular (pela rede)" e o endereço dele.
Celular Android: app IP Webcam, endereço "ip:8080/shot.jpg" (qualquer endereço que devolva uma foto JPEG serve).
"""
import itertools
import json
import math
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PySide6.QtCore import QBuffer, QPointF, QRectF, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtMultimedia import QCamera, QMediaCaptureSession, QMediaDevices, QVideoSink
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QSlider, QVBoxLayout, QWidget)

from .. import camadas as cm
from .. import geometria as g

ORDEM = ("cima-esquerda (trás, à esquerda)", "cima-direita (trás, à direita)", "baixo-direita (frente, à direita)",
         "baixo-esquerda (frente, à esquerda)")
LADOS = ("TRÁS", "DIREITA", "FRENTE", "ESQUERDA")  # lado entre o canto i e o i+1 (tela do RedBlack = máquina vista de frente)
DICA = "Roda do mouse = zoom · botão direito arrasta a imagem · arraste os pontos amarelos para acertar."
PORTA = 8765
MARGEM = 20.0  # mm da borda da mesa até o centro de cada marca gravada
CAMADA_MARCAS = "Marcas da câmera (teste)"
REDE = "rede"  # item do combo: imagem vinda do RedBlack de outro PC


def url_da_camera(endereco):
    """"WIN-PC" -> http://WIN-PC:8765/camera.jpg (RedBlack do outro PC); com caminho ("ip:8080/shot.jpg" do app
    IP Webcam do celular) ou http:// -> usa como está."""
    e = endereco.strip()
    if "/" in e:
        return e if e.lower().startswith(("http://", "https://")) else "http://" + e
    return f"http://{e if ':' in e else f'{e}:{PORTA}'}/camera.jpg"


class Compartilhar:
    """Serve o último quadro da webcam como JPEG para o RedBlack de outro PC da casa. Só /camera.jpg."""

    def __init__(self, porta=PORTA):
        self.jpeg = b""
        dono = self

        class Pedido(BaseHTTPRequestHandler):
            def do_GET(self):
                corpo = dono.jpeg
                if self.path.split("?")[0] != "/camera.jpg" or not corpo:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(corpo)

            def log_message(self, *_):  # o .exe não tem console: escrever no stderr quebraria
                pass

        self.servidor = ThreadingHTTPServer(("", porta), Pedido)
        self.servidor.daemon_threads = True
        self.porta = self.servidor.server_address[1]
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def parar(self):
        self.servidor.shutdown()
        self.servidor.server_close()


def marcas_mm(mesa_w, mesa_h):
    """Centros das 4 marcas de alinhamento (mm da mesa, Y para baixo), na ordem dos cliques."""
    m = MARGEM
    return [(m, m), (mesa_w - m, m), (mesa_w - m, mesa_h - m), (m, mesa_h - m)]


def caminho_marcas(mesa_w, mesa_h):
    """Cruz com círculo em cada marca + uma no centro (a do centro só confere a lente, não entra no cálculo)."""
    p = QPainterPath()
    for x, y in marcas_mm(mesa_w, mesa_h) + [(mesa_w / 2, mesa_h / 2)]:
        p.addEllipse(QPointF(x, y), 5, 5)
        p.moveTo(x - 9, y)
        p.lineTo(x + 9, y)
        p.moveTo(x, y - 9)
        p.lineTo(x, y + 9)
    return p


def transformacao(pontos, larg_px, alt_px, mesa_w, mesa_h, marcas=False):
    """4 cliques (x, y em 0..1 da imagem) -> QTransform de pixel da imagem para mm da mesa (Y para baixo).
    marcas=False: os cliques são os cantos da mesa; True: os centros das marcas gravadas (mais preciso: o 0,0 do
    laser nem sempre fica no canto físico da mesa)."""
    if len(pontos) != 4:
        return None
    img = QPolygonF([QPointF(x * larg_px, y * alt_px) for x, y in pontos])
    alvo = marcas_mm(mesa_w, mesa_h) if marcas else [(0, 0), (mesa_w, 0), (mesa_w, mesa_h), (0, mesa_h)]
    mesa = QPolygonF([QPointF(x, y) for x, y in alvo])
    t = QTransform()
    return t if QTransform.quadToQuad(img, mesa, t) else None


def achar_marcas(img, anteriores=None):
    """Acha sozinho as 4 cruzes gravadas (Criar marcas de teste) no quadro da câmera.
    Devolve os 4 centros (x, y em 0..1) na ordem de ORDEM, ou None. As cruzes são iguais: para saber qual é a 1,
    segue o giro da calibração anterior; sem ela, supõe o topo da imagem = fundo da mesa (botão Girar corrige).
    Tenta em algumas escalas (a cruz precisa dar ~15-40 px para o detector)."""
    for largura in (640, 960, 480, 1280):
        if largura <= max(img.width(), 480):
            w, h, cands, luz = _cruzes(img, largura)
            pontos = _escolher(w, h, cands, luz)
            if pontos is not None:
                return _ordenar([(x / w, y / h) for x, y in pontos], anteriores)
    return None


def _ordenar(pontos, anteriores):
    """Gira a lista (já no sentido do relógio) até a cruz 1 ficar no canto certo."""
    ref = anteriores if anteriores and len(anteriores) == 4 else [(0, 0), (1, 0), (1, 1), (0, 1)]

    def dirs(ps):
        cx, cy = sum(p[0] for p in ps) / 4, sum(p[1] for p in ps) / 4
        return [math.atan2(y - cy, x - cx) for x, y in ps]
    alvo = dirs(ref)
    return max((pontos[k:] + pontos[:k] for k in range(4)),
               key=lambda ps: sum(math.cos(a - b) for a, b in zip(dirs(ps), alvo)))


def _escolher(w, h, cands, luz):
    """Das manchas em forma de cruz, as 4 que são mesmo as da chapa: têm a cruz do centro no cruzamento das
    diagonais, medem os 18 mm gravados (vistas pela calibração que elas dão) e estão na mesma chapa clara. O que está
    em volta da mesa não passa."""
    cands = sorted(cands, key=lambda c: -c[2] * c[3])[:60]

    def erro(quad):
        a = [(quad[(i + 1) % 4][0] - quad[i][0], quad[(i + 1) % 4][1] - quad[i][1]) for i in range(4)]
        if any(a[i][0] * a[(i + 1) % 4][1] - a[i][1] * a[(i + 1) % 4][0] <= 0 for i in range(4)):
            return 9.0  # precisa ser convexo e no sentido do relógio
        area = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(quad, quad[1:] + quad[:1]))) / 2
        if area < 0.05 * w * h:
            return 9.0
        pior = 0.0
        for mesa_w, mesa_h in ((g.BED_W, g.BED_H), (g.BED_H, g.BED_W)):  # a câmera pode estar girada 90°
            alvo, t = marcas_mm(mesa_w, mesa_h), QTransform()
            if not QTransform.quadToQuad(QPolygonF([QPointF(*p) for p in alvo]),
                                         QPolygonF([QPointF(c[0], c[1]) for c in quad]), t):
                return 9.0
            e = 0.0
            for (x, y), c in zip(alvo, quad):
                pontas = [t.map(QPointF(x + dx, y + dy)) for dx, dy in ((-9, 0), (9, 0), (0, -9), (0, 9))]
                for tam, lado in ((c[2], [q.x() for q in pontas]), (c[3], [q.y() for q in pontas])):
                    e = max(e, abs(math.log(tam / (max(lado) - min(lado) + 1.5))))
            if e < 0.45 and not mesma_chapa(t, alvo):
                e = 9.0
            pior = e if mesa_w == g.BED_W else min(pior, e)
        return pior

    def mesma_chapa(t, alvo):
        """A chapa é clara em volta de cada cruz e também entre uma cruz e a outra (a bancada em volta não é)."""
        volta = [sorted(luz(t.map(QPointF(x + dx, y + dy))) for dx in (-13, 13) for dy in (-13, 13))[2]
                 for x, y in alvo]
        entre = [luz(t.map(QPointF(a[0] + (b[0] - a[0]) * k / 10, a[1] + (b[1] - a[1]) * k / 10)))
                 >= 0.55 * min(volta) for a, b in zip(alvo, alvo[1:] + alvo[:1]) for k in range(1, 10)]
        return min(volta) > 0.4 * max(volta) and sum(entre) >= 0.75 * len(entre)

    melhor = (0.45, None)  # até ~1,5x maior ou menor do que deveria
    relogio = lambda q: sorted(q, key=lambda c: math.atan2(c[1] - sum(k[1] for k in q) / 4,  # noqa: E731
                                                           c[0] - sum(k[0] for k in q) / 4))
    for c in cands:  # 1) com a cruz do centro: duas diagonais que passam por ela
        outros, diag = [k for k in cands if k is not c], []
        for i, a in enumerate(outros):
            for b in outros[i + 1:]:
                ux, uy, vx, vy = b[0] - a[0], b[1] - a[1], c[0] - a[0], c[1] - a[1]
                n2 = ux * ux + uy * uy
                if n2 > (0.2 * w) ** 2 and 0.2 < (ux * vx + uy * vy) / n2 < 0.8 \
                        and abs(ux * vy - uy * vx) / math.sqrt(n2) < 0.2 * max(c[2], c[3]) + 1:
                    diag.append((a, b))
        for i, d1 in enumerate(diag[:200]):
            for d2 in diag[i + 1:200]:
                if len({id(k) for k in d1 + d2}) == 4:
                    quad = relogio(list(d1 + d2))
                    e = erro(quad)
                    if e < melhor[0]:
                        melhor = (e, quad)
    if melhor[1] is None:  # 2) a do centro está coberta: uma em cada quarto da imagem, com exigência maior de tamanho
        quartos = [[c for c in cands if (c[0] < w / 2) == (kx == 0) and (c[1] < h / 2) == (ky == 0)][:8]
                   for kx, ky in ((0, 0), (1, 0), (1, 1), (0, 1))]
        melhor = (0.25, None)
        for quad in itertools.product(*quartos):
            e = erro(list(quad))
            if e < melhor[0]:
                melhor = (e, list(quad))
    return None if melhor[1] is None else [(c[0], c[1]) for c in melhor[1]]


def _cruzes(img, largura):
    """Manchas em forma de cruz: (largura e altura da imagem reduzida, [(centro x, centro y, tamanho x, tamanho y)],
    função que dá o brilho num ponto dela)."""
    q = img.scaledToWidth(min(largura, img.width()), Qt.SmoothTransformation).convertToFormat(QImage.Format_Grayscale8)
    w, h, bpl = q.width(), q.height(), q.bytesPerLine()
    px = bytes(q.constBits())[:bpl * h]
    # limiar adaptativo: escuro = bem abaixo da média da vizinhança (aguenta luz desigual na mesa)
    soma = [0] * ((w + 1) * (h + 1))
    for y in range(h):
        acc, base, ant = 0, (y + 1) * (w + 1), y * (w + 1)
        for x in range(w):
            acc += px[y * bpl + x]
            soma[base + x + 1] = soma[ant + x + 1] + acc
    r = max(4, w // 40)
    escuro = bytearray(w * h)
    for y in range(h):
        y0, y1 = max(0, y - r), min(h, y + r + 1)
        for x in range(w):
            x0, x1 = max(0, x - r), min(w, x + r + 1)
            tot = soma[y1 * (w + 1) + x1] - soma[y0 * (w + 1) + x1] - soma[y1 * (w + 1) + x0] + soma[y0 * (w + 1) + x0]
            if px[y * bpl + x] * (y1 - y0) * (x1 - x0) < tot * 0.85:
                escuro[y * w + x] = 1
    # manchas ligadas; cruz = mancha mais ou menos quadrada, vazada, com uma linha e uma coluna que a atravessam
    cands, visto = [], bytearray(w * h)
    for i0 in range(w * h):
        if not escuro[i0] or visto[i0]:
            continue
        pilha, pts = [i0], []
        visto[i0] = 1
        while pilha:
            i = pilha.pop()
            pts.append(i)
            x, y = i % w, i // w
            for dx in (-1, 0, 1):  # 8 vizinhos: linha fina e inclinada não se parte
                if not 0 <= x + dx < w:
                    continue
                for j in (i + dx - w, i + dx, i + dx + w):
                    if 0 <= j < w * h and escuro[j] and not visto[j]:
                        visto[j] = 1
                        pilha.append(j)
        if not 10 <= len(pts) <= 4000:
            continue
        xs, ys = [i % w for i in pts], [i // w for i in pts]
        bw, bh = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        if not (5 <= bw <= w / 4 and 5 <= bh <= h / 4 and 0.6 <= bw / bh <= 1.6) or len(pts) > 0.5 * bw * bh:
            continue
        col, lin = {}, {}
        for x, y in zip(xs, ys):
            col[x] = col.get(x, 0) + 1
            lin[y] = lin.get(y, 0) + 1
        # faixa de 3 px: a perspectiva entorta um pouco os braços
        col = {x: col.get(x - 1, 0) + col[x] + col.get(x + 1, 0) for x in col}
        lin = {y: lin.get(y - 1, 0) + lin[y] + lin.get(y + 1, 0) for y in lin}
        mc, ml = max(col.values()), max(lin.values())
        if ml < 0.6 * bw or mc < 0.6 * bh:
            continue
        cx = sum(x for x, n in col.items() if n >= 0.8 * mc) / sum(1 for n in col.values() if n >= 0.8 * mc)
        cy = sum(y for y, n in lin.items() if n >= 0.8 * ml) / sum(1 for n in lin.values() if n >= 0.8 * ml)
        cands.append((cx + 0.5, cy + 0.5, bw, bh))
    return w, h, cands, lambda q: px[int(q.y()) * bpl + int(q.x())] if 0 <= q.x() < w and 0 <= q.y() < h else 0


def melhor_formato(formatos):
    """O formato mais nítido até Full HD (acima disso o desenho fica pesado). O padrão do Windows costuma ser um
    pequeno; escolher sempre o mesmo também mantém a calibração, que depende do recorte da imagem."""
    def nota(f):
        r = f.resolution()
        cabe = r.width() <= 1920 and r.height() <= 1200
        area = r.width() * r.height()
        return cabe, area if cabe else -area, min(f.maxFrameRate(), 30)
    return max((f for f in formatos if f.maxFrameRate() >= 4), key=nota, default=None)


def _cinza(img, largura):
    q = img.scaledToWidth(largura, Qt.SmoothTransformation).convertToFormat(QImage.Format_Grayscale8)
    return q.width(), q.height(), q.bytesPerLine(), bytes(q.constBits())


class Melhorar:
    """Deixa a imagem da mesa clara e limpa: média dos últimos quadros (tira o chuvisco de pouca luz) e níveis
    medidos só dentro da mesa (a bancada escura em volta não conta)."""

    def __init__(self):
        self.soma, self.antes, self.niveis = None, None, None

    def __call__(self, img, pontos, brilho=0):
        w, h, bpl, px = _cinza(img, 160)
        mexeu = self.antes is None or len(self.antes) != len(px) or self.soma.size() != img.size()
        if not mexeu:  # alguém pondo a peça: recomeça a média para não deixar rastro
            dif = [abs(a - b) for a, b in zip(px[::3], self.antes[::3])]
            media = sum(dif) / len(dif)
            mexeu = sum(d > media * 2 + 12 for d in dif) > 0.004 * len(dif) or media > 12
        self.antes = px
        if mexeu:
            self.soma, self.n = img.convertToFormat(QImage.Format_RGBA64_Premultiplied), 1
        else:
            self.n = min(self.n + 1, 8)
            p = QPainter(self.soma)
            p.setOpacity(1 / self.n)
            p.drawImage(0, 0, img)
            p.end()
        if len(pontos) == 4:
            mesa = QPolygonF([QPointF(x * w, y * h) for x, y in pontos])
            dentro = sorted(px[y * bpl + x] for y in range(0, h, 2) for x in range(0, w, 2)
                            if mesa.containsPoint(QPointF(x, y), Qt.OddEvenFill))
        else:
            dentro = []
        dentro = dentro or sorted(px[::5])
        n = len(dentro)
        novo = [dentro[int(n * f)] for f in (0.01, 0.5, 0.985)]
        if self.niveis is None or mexeu:
            self.niveis = novo
        else:  # devagar, para o fundo não piscar
            self.niveis = [0.8 * a + 0.2 * b for a, b in zip(self.niveis, novo)]
        preto, meio, branco = self.niveis
        preto = min(preto, 0.35 * branco)
        faixa = max(branco - preto, 24)  # no máximo ~10x: imagem toda preta não vira só ruído
        alvo = min(max(150 + brilho, 40), 225) / 255  # a chapa (o que mais aparece na mesa) fica clara
        gama = math.log(alvo) / math.log(min(max((meio - preto) / faixa, 0.03), 0.97))
        gama = min(max(gama, 0.4), 1.6)
        tabela = bytes(min(255, int(255 * min(max((v - preto) / faixa, 0), 1) ** gama + 0.5)) for v in range(256))
        q = self.soma.convertToFormat(QImage.Format_RGB888)
        dados = bytes(q.constBits()).translate(tabela)
        return QImage(dados, q.width(), q.height(), q.bytesPerLine(), QImage.Format_RGB888).copy()


def acompanhar(ref, img, pontos):
    """A câmera saiu do lugar desde a calibração? Compara pedaços da imagem de FORA da mesa (a peça em cima dela
    muda, a máquina e a bancada não) com a foto guardada na calibração.
    Devolve (pontos corrigidos, quanto andou em 0..1) ou None se não deu para conferir."""
    if ref.isNull() or img.isNull() or len(pontos) != 4 \
            or abs(ref.width() / ref.height() - img.width() / img.height()) > 0.01:
        return None
    pares = []
    for larg, meia, passo, alcance in ((320, 12, 2, 14), (1280, 20, 3, 5)):
        w, h, bpl, a = _cinza(ref, larg)
        _, _, _, b = _cinza(img, larg)
        mesa = QPolygonF([QPointF(x * w, y * h) for x, y in pontos])
        desl = [(i, j) for j in range(-meia, meia + 1, passo) for i in range(-meia, meia + 1, passo)]

        def pedaco(px, cx, cy):
            v = [px[(cy + j) * bpl + cx + i] for i, j in desl]
            m = sum(v) / len(v)
            v = [k - m for k in v]
            return v, math.sqrt(sum(k * k for k in v))
        if not pares:  # 1ª volta: escolhe os pedaços com mais detalhe fora da mesa
            cand = []
            for gy in range(7):
                for gx in range(11):
                    m = meia + 1
                    x, y = m + (w - 2 * m) * gx // 10, m + (h - 2 * m) * gy // 6
                    if not any(mesa.containsPoint(QPointF(x + i, y + j), Qt.OddEvenFill)
                               for i in (-meia, 0, meia) for j in (-meia, 0, meia)):
                        cand.append((pedaco(a, x, y)[1], x / w, y / h, x / w, y / h))
            pares = sorted(cand, reverse=True)[:16]
        novos = []
        for _, x, y, u, v in pares:
            x0, y0, u0, v0 = round(x * w), round(y * h), round(u * w), round(v * h)
            if not (meia <= x0 < w - meia and meia <= y0 < h - meia):
                continue
            pa, na = pedaco(a, x0, y0)
            if na < 6 * math.sqrt(len(desl)):
                continue  # liso: não serve de referência
            notas = {}
            for dy in range(-alcance, alcance + 1):
                for dx in range(-alcance, alcance + 1):
                    cx, cy = u0 + dx, v0 + dy
                    if meia <= cx < w - meia and meia <= cy < h - meia:
                        pb, nb = pedaco(b, cx, cy)
                        notas[cx, cy] = sum(map(float.__mul__, pa, pb)) / (na * nb + 1e-6)
            if notas:
                (cx, cy), nota = max(notas.items(), key=lambda t: t[1])
                if nota > 0.75:
                    novos.append((nota, x0 / w, y0 / h, cx / w, cy / h))
        pares = novos
    if len(pares) < 4:
        return None
    prop = img.height() / img.width()
    de = [complex(p[1], p[2] * prop) for p in pares]
    para = [complex(p[3], p[4] * prop) for p in pares]
    melhor = []
    for i, j in itertools.combinations(range(len(de)), 2):  # deslocamento + giro + zoom que a maioria confirma
        if abs(de[i] - de[j]) > 0.15:
            k = (para[i] - para[j]) / (de[i] - de[j])
            c = para[i] - k * de[i]
            certos = [n for n in range(len(de)) if abs(k * de[n] + c - para[n]) < 0.004]
            if len(certos) > len(melhor):
                melhor = certos
    if len(melhor) < max(4, 0.6 * len(de)):
        return None
    md, mp = sum(de[n] for n in melhor) / len(melhor), sum(para[n] for n in melhor) / len(melhor)
    k = sum((para[n] - mp) * (de[n] - md).conjugate() for n in melhor) / sum(abs(de[n] - md) ** 2 for n in melhor)
    novo = [k * (complex(x, y * prop) - md) + mp for x, y in pontos]
    andou = max(abs(q - complex(x, y * prop)) for q, (x, y) in zip(novo, pontos))
    return [(q.real, q.imag / prop) for q in novo], andou


class _Imagem(QWidget):
    """Quadro ao vivo com zoom (roda), arrastar a imagem (botão direito) e arrastar os 4 cantos; cliques em 0..1."""

    def __init__(self, ao_clicar, ao_soltar):
        super().__init__()
        self.quadro, self.pontos, self.ao_clicar, self.ao_soltar = QImage(), [], ao_clicar, ao_soltar
        self.zoom, self.centro, self._arrasto, self._pan = 1.0, [0.5, 0.5], None, None
        self.setMinimumSize(480, 300)
        self.setAccessibleName("Imagem da câmera")

    def _alvo(self):
        if self.quadro.isNull():
            return QRectF()
        s = min(self.width() / self.quadro.width(), self.height() / self.quadro.height()) * self.zoom
        w, h = self.quadro.width() * s, self.quadro.height() * s
        return QRectF(self.width() / 2 - self.centro[0] * w, self.height() / 2 - self.centro[1] * h, w, h)

    def _norm(self, pos):
        r = self._alvo()
        return ((pos.x() - r.left()) / r.width(), (pos.y() - r.top()) / r.height())

    def _tela(self):
        r = self._alvo()
        return [QPointF(r.left() + x * r.width(), r.top() + y * r.height()) for x, y in self.pontos]

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#15171a"))
        r = self._alvo()
        if r.isEmpty():
            p.setPen(QColor("#ccc"))
            p.drawText(self.rect(), Qt.AlignCenter, "Sem imagem (escolha a câmera)")
            return
        p.drawImage(r, self.quadro)
        tela = self._tela()
        if len(tela) == 4:
            p.setPen(QPen(QColor("#ffcc33"), 2))
            p.drawPolygon(QPolygonF(tela))
            ox, oy = g.canto_origem()
            origem = {(0, 0): 0, (1, 0): 1, (1, 1): 2, (0, 1): 3}[(int(ox > 0), int(oy > 0))]
            for i, nome in enumerate(LADOS):
                self._etiqueta(p, (tela[i] + tela[(i + 1) % 4]) / 2, nome, "#ffcc33")
            meio = sum(tela, QPointF()) / 4
            fora = tela[origem] - meio  # para fora da mesa, sem cobrir o ponto do canto
            self._etiqueta(p, tela[origem] + fora * (26 / max(fora.manhattanLength(), 1)), "0,0", "#ff5a5a")
        for i, q in enumerate(tela):
            p.setPen(QPen(QColor(20, 22, 26), 3))
            p.drawEllipse(q, 7, 7)
            p.setPen(QPen(QColor("#ffcc33"), 1.5))
            p.drawEllipse(q, 7, 7)
            p.drawLine(q - QPointF(12, 0), q + QPointF(12, 0))  # cruz fina para mirar o canto com zoom
            p.drawLine(q - QPointF(0, 12), q + QPointF(0, 12))
            p.drawText(q + QPointF(10, -10), str(i + 1))

    @staticmethod
    def _etiqueta(p, centro, texto, cor):
        caixa = QRectF(0, 0, p.fontMetrics().horizontalAdvance(texto) + 10, p.fontMetrics().height() + 4)
        caixa.moveCenter(centro)
        p.fillRect(caixa, QColor(20, 22, 26, 200))
        p.setPen(QColor(cor))
        p.drawText(caixa, Qt.AlignCenter, texto)

    def mousePressEvent(self, e):
        r = self._alvo()
        if r.isEmpty():
            return
        if e.button() in (Qt.RightButton, Qt.MiddleButton):
            self._pan = e.position()
            return
        if e.button() != Qt.LeftButton:
            return
        for i, q in enumerate(self._tela()):
            if (q - e.position()).manhattanLength() < 16:
                self._arrasto = i
                self.setCursor(Qt.ClosedHandCursor)
                return
        if r.contains(e.position()):
            self.ao_clicar(self._norm(e.position()))

    def mouseMoveEvent(self, e):
        if self._arrasto is not None:
            x, y = self._norm(e.position())
            self.pontos[self._arrasto] = (min(max(x, 0.0), 1.0), min(max(y, 0.0), 1.0))
            self.update()
        elif self._pan is not None:
            r, d = self._alvo(), e.position() - self._pan
            self._pan = e.position()
            self.centro = [self.centro[0] - d.x() / r.width(), self.centro[1] - d.y() / r.height()]
            self.update()

    def mouseReleaseEvent(self, _):
        if self._arrasto is not None:
            self._arrasto = None
            self.unsetCursor()
            self.ao_soltar()
        self._pan = None

    def wheelEvent(self, e):
        if self._alvo().isEmpty():
            return
        u = self._norm(e.position())
        self.zoom = min(max(self.zoom * (1.25 if e.angleDelta().y() > 0 else 0.8), 1.0), 12.0)
        if self.zoom == 1.0:
            self.centro = [0.5, 0.5]
        else:  # o ponto embaixo do mouse fica parado
            r = self._alvo()
            self.centro = [u[0] - (e.position().x() - self.width() / 2) / r.width(),
                           u[1] - (e.position().y() - self.height() / 2) / r.height()]
        self.update()


class DialogoCamera(QDialog):
    def __init__(self, parent, settings, view):
        super().__init__(parent)
        self.settings, self.view, self.camera = settings, view, None
        self.setWindowTitle("Câmera (webcam) para posicionar")
        self.sessao, self.sink = QMediaCaptureSession(self), QVideoSink(self)
        self.sessao.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self._quadro)
        self.calibrando = False
        self.servidor, self._ultimo_jpeg, self._pedido, self._erro_rede = None, 0.0, None, False
        self._ultimo_fundo = self._ultimo_quadro = 0.0
        self.melhorar, self._conferida, self._pontos_calib = Melhorar(), False, []
        self.rede = QNetworkAccessManager(self)
        self.timer_rede = QTimer(self)
        self.timer_rede.timeout.connect(self._buscar)
        self.finished.connect(self._parar)  # Esc ou X: solta a webcam (se não estiver em uso)

        self.combo = QComboBox()
        self.combo.setAccessibleName("Câmera")
        self.imagem = _Imagem(self._clique, self._salvar_pontos)
        try:
            self.imagem.pontos = [tuple(p) for p in json.loads(settings.value("camera/pontos", "[]"))][:4]
        except (ValueError, TypeError):
            self.imagem.pontos = []
        self._pontos_calib = list(self.imagem.pontos)  # os da calibração; os em uso acompanham a câmera
        self.por_marcas = QComboBox()
        self.por_marcas.setAccessibleName("Calibrar por")
        self.por_marcas.addItems(["Calibrar pelos cantos da mesa", "Calibrar pelas marcas gravadas (mais preciso)"])
        self.por_marcas.setCurrentIndex(int(settings.value("camera/marcas", False, type=bool)))
        self.por_marcas.currentIndexChanged.connect(lambda _: self._calibrar())
        b_marcas = QPushButton("Criar marcas de teste no projeto")
        b_marcas.setToolTip(f"4 cruzes a {MARGEM:g} mm das bordas + 1 no centro, numa camada de linha fraca. Grave numa "
                            "chapa que cubra a mesa (origem absoluta), não mexa nela e calibre clicando nas cruzes.")
        b_marcas.clicked.connect(self.criar_marcas)
        self.aviso = QLabel()
        self.aviso.setWordWrap(True)
        b_cal = QPushButton("1. Calibrar (clicar os 4 cantos)")
        b_cal.clicked.connect(self._calibrar)
        b_auto = QPushButton("Calibrar sozinho pelas marcas")
        b_auto.setToolTip("Acha as 4 cruzes gravadas na imagem e calibra sem cliques. Precisa das marcas gravadas "
                          "(botão Criar marcas de teste) e da câmera com o fundo da mesa no topo da imagem.")
        b_auto.clicked.connect(self.calibrar_sozinho)
        b_girar = QPushButton("Girar 90°")
        b_girar.setToolTip("Se a imagem ficou deitada em relação à mesa: passa o canto 1 para o ponto seguinte. "
                           "O programa lembra para as próximas calibrações.")
        b_girar.clicked.connect(self.girar)
        self.brilho = QSlider(Qt.Horizontal)
        self.brilho.setAccessibleName("Brilho da imagem")
        self.brilho.setToolTip("O brilho é ajustado sozinho pela mesa; aqui deixa mais claro ou mais escuro.")
        self.brilho.setRange(-75, 75)
        self.brilho.setValue(settings.value("camera/brilho", 0, type=int))
        self.brilho.valueChanged.connect(lambda v: settings.setValue("camera/brilho", v))
        b_usar = QPushButton("2. Usar como fundo do desenho")
        b_usar.setDefault(True)
        b_usar.clicked.connect(self.usar_como_fundo)
        b_tirar = QPushButton("Tirar fundo")
        b_tirar.clicked.connect(self.tirar_fundo)
        self.ao_vivo = QCheckBox("Fundo ao vivo")
        self.ao_vivo.setToolTip("O fundo do desenho acompanha a câmera (mesmo com esta janela fechada). "
                                "Desligado: clique em \"Usar como fundo\" para atualizar a foto.")
        self.ao_vivo.setChecked(settings.value("camera/ao_vivo", True, type=bool))
        self.ao_vivo.toggled.connect(lambda on: settings.setValue("camera/ao_vivo", on))
        self.endereco = QLineEdit(settings.value("camera/rede", "WIN-5O6OED1OA8S"))
        self.endereco.setAccessibleName("Endereço do PC que tem a webcam")
        self.endereco.setToolTip("Outro PC: nome ou IP (o nome não muda quando o roteador troca o IP).\n"
                                 "Celular com o app IP Webcam: o IP que o app mostra + :8080/shot.jpg "
                                 "(ex.: 192.168.0.50:8080/shot.jpg)")
        self.endereco.editingFinished.connect(self._ligar)
        self.compartilhar = QCheckBox("Compartilhar esta webcam com o outro PC")
        self.compartilhar.setToolTip("Deixe esta janela aberta. Na 1ª vez o Windows pergunta: clique em Permitir acesso. "
                                     "Qualquer aparelho da rede da casa vê a imagem enquanto estiver marcado.")
        self.compartilhar.toggled.connect(self._compartilhar)
        lay = QVBoxLayout(self)
        topo = QHBoxLayout()
        topo.addWidget(self.combo, 1)
        topo.addWidget(self.endereco)
        topo.addWidget(self.compartilhar)
        lay.addLayout(topo)
        meio = QHBoxLayout()
        meio.addWidget(self.por_marcas, 1)
        meio.addWidget(b_marcas)
        lay.addLayout(meio)
        lay.addWidget(self.imagem, 1)
        luz = QHBoxLayout()
        luz.addWidget(QLabel("Brilho"))
        luz.addWidget(self.brilho, 1)
        lay.addLayout(luz)
        lay.addWidget(self.aviso)
        h = QHBoxLayout()
        for b in (b_cal, b_auto, b_girar, b_usar, self.ao_vivo, b_tirar):
            h.addWidget(b)
        lay.addLayout(h)
        self.resize(760, 600)

        salvo = settings.value("camera/dispositivo", "")
        for d in QMediaDevices.videoInputs():
            self.combo.addItem(d.description(), d)
            if bytes(d.id()).decode(errors="ignore") == salvo:
                self.combo.setCurrentIndex(self.combo.count() - 1)
        self.combo.addItem("Câmera de outro PC ou celular (pela rede)", REDE)
        if salvo == REDE or self.combo.count() == 1:
            self.combo.setCurrentIndex(self.combo.count() - 1)
        self.combo.currentIndexChanged.connect(lambda _: self._ligar())
        self._texto()

    def showEvent(self, e):
        super().showEvent(e)
        self._ligar()

    def _parar(self):
        if self.compartilhar.isChecked() or (self.ao_vivo.isChecked() and self.view.fundo_camera is not None):
            return  # fundo ao vivo / compartilhando: a câmera continua com a janela fechada
        self.timer_rede.stop()
        if self.camera is not None:
            self.camera.stop()  # libera a webcam para outros programas

    def _ligar(self):
        self.melhorar, self._conferida = Melhorar(), False
        if self.camera is not None:
            self.camera.stop()
            self.camera.deleteLater()
            self.camera = None
        self.timer_rede.stop()
        d = self.combo.currentData()
        rede = isinstance(d, str)
        self.endereco.setVisible(rede)
        self.compartilhar.setVisible(not rede)
        if rede:
            self.compartilhar.setChecked(False)
            ip = self.endereco.text().strip()
            self.settings.setValue("camera/dispositivo", REDE)
            self.settings.setValue("camera/rede", ip)
            self.url = QUrl(url_da_camera(ip))
            self.timer_rede.start(200)
            return
        self.settings.setValue("camera/dispositivo", bytes(d.id()).decode(errors="ignore"))
        self.camera = QCamera(d, self)
        formato = melhor_formato(d.videoFormats())
        if formato is not None:
            self.camera.setCameraFormat(formato)
        self.sessao.setCamera(self.camera)
        self.camera.start()

    def _compartilhar(self, ligar):
        if self.servidor is not None:
            self.servidor.parar()
            self.servidor = None
        if ligar:
            try:
                self.servidor = Compartilhar()
            except OSError as e:
                self.compartilhar.setChecked(False)
                QMessageBox.warning(self, "Câmera", f"Não deu para compartilhar na porta {PORTA}: {e}")

    def _buscar(self):
        if self._pedido is None:  # um pedido por vez: rede lenta não empilha
            req = QNetworkRequest(self.url)
            req.setTransferTimeout(3000)
            self._pedido = r = self.rede.get(req)
            r.finished.connect(lambda: self._chegou(r))

    def _chegou(self, r):
        if r is self._pedido:
            self._pedido = None
        r.deleteLater()
        if not self.timer_rede.isActive():
            return
        img = QImage.fromData(r.readAll()) if r.error() == QNetworkReply.NoError else QImage()
        if img.isNull():
            self._erro_rede = True
            self.aviso.setText(f"Sem imagem de {self.url.host()}. No PC da webcam: abra a Câmera do RedBlack e marque "
                               "\"Compartilhar esta webcam\" (e deixe a janela aberta).")
            return
        if self._erro_rede:
            self._erro_rede = False
            self._texto()
        self._novo_quadro(img)

    def _novo_quadro(self, img):
        """img: quadro cru da câmera."""
        img = self.melhorar(img, self.imagem.pontos, self.brilho.value())
        self.imagem.quadro = img
        if not self._conferida and not self.calibrando and self.melhorar.n >= 3:
            self._conferida = True
            self._conferir(img)
        celular = getattr(self.parent(), "controle_celular", None)
        if celular is not None:
            celular.quadro(img)
        if self.isVisible():
            self.imagem.update()
        agora = time.monotonic()
        if self.ao_vivo.isChecked() and self.view.fundo_camera is not None and agora - self._ultimo_fundo > 0.3:
            self._ultimo_fundo = agora  # ~3 por segundo: redesenhar a mesa toda é caro em projeto grande
            self._fundo_de(img)

    def _quadro(self, frame):
        agora = time.monotonic()
        if agora - self._ultimo_quadro < 0.12:  # ~8 por segundo chegam: melhorar a imagem custa
            return
        self._ultimo_quadro = agora
        img = frame.toImage()
        if not img.isNull():
            self._novo_quadro(img)
            if self.servidor is not None and time.monotonic() - self._ultimo_jpeg > 0.15:
                self._ultimo_jpeg = time.monotonic()
                buf = QBuffer()
                buf.open(QBuffer.WriteOnly)
                img.save(buf, "JPG", 92)
                self.servidor.jpeg = bytes(buf.data())

    def _texto(self):
        n = len(self.imagem.pontos)
        if self.calibrando and n < 4:
            alvo = "no centro da cruz gravada" if self.por_marcas.currentIndex() else "no canto da mesa"
            self.aviso.setText(f"Clique {alvo} {n + 1}: {ORDEM[n]}. " + DICA)
        elif n == 4:
            self.aviso.setText("Calibrada e salva (vale para as próximas vezes). Coloque a peça e "
                               "clique em \"Usar como fundo do desenho\". " + DICA)
        else:
            self.aviso.setText("Primeiro calibre: clique em Calibrar e depois nos 4 cantos da mesa na imagem. " + DICA)

    @staticmethod
    def _arquivo_ref():
        base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation) or os.path.expanduser("~")
        return os.path.join(base, "camera_calibracao.jpg")

    def _conferir(self, img):
        """Ao ligar: a câmera está onde estava quando foi calibrada? Se andou um pouco, os pontos andam junto."""
        if len(self._pontos_calib) != 4 or not self.settings.value("camera/com_foto", False, type=bool):
            if len(self._pontos_calib) == 4:
                self.aviso.setText("Calibração feita numa versão anterior: calibre de novo uma vez. Depois disso o "
                                   "programa confere sozinho se a câmera saiu do lugar. " + DICA)
            return
        r = acompanhar(QImage(self._arquivo_ref()), img, self._pontos_calib)
        if r is None:
            self.aviso.setText("Atenção: não deu para confirmar que a câmera está no mesmo lugar da calibração. Veja "
                               "se os pontos amarelos estão certos; se não, calibre de novo. " + DICA)
            return
        pontos, andou = r
        if andou > 0.12:
            self.aviso.setText("A câmera saiu muito do lugar. Calibre de novo. " + DICA)
            return
        self.imagem.pontos = pontos
        self.imagem.update()
        if self.view.fundo_camera is not None:
            self._fundo_de(img)
        self.aviso.setText(("A câmera tinha saído um pouco do lugar e o alinhamento foi corrigido sozinho. "
                            if andou > 0.002 else "Câmera no mesmo lugar da calibração. ") + DICA)

    def girar(self):
        if len(self.imagem.pontos) == 4:
            self.imagem.pontos = self.imagem.pontos[1:] + self.imagem.pontos[:1]
            self._salvar_pontos()
            self.imagem.update()

    def _calibrar(self):
        self.calibrando, self.imagem.pontos = True, []
        self.imagem.update()
        self._texto()

    def calibrar_sozinho(self):
        pontos = achar_marcas(self.imagem.quadro, self._pontos_calib)
        if pontos is None:
            self.aviso.setText("Não achei as 4 cruzes. Confira se a chapa com as marcas está na mesa, bem iluminada "
                               "e inteira na imagem; senão calibre clicando (botão 1). " + DICA)
            return
        self.por_marcas.blockSignals(True)
        self.por_marcas.setCurrentIndex(1)
        self.por_marcas.blockSignals(False)
        self.calibrando, self.imagem.pontos = False, [tuple(p) for p in pontos]
        self._salvar_pontos()
        self.imagem.update()
        self.aviso.setText("Calibrada sozinha pelas 4 cruzes. Confira se os pontos amarelos estão no centro de cada "
                           "cruz e o 0,0 no canto certo (senão, Girar 90°) e clique em \"Usar como fundo do "
                           "desenho\". " + DICA)

    def _clique(self, pt):
        if not self.calibrando:
            return
        self.imagem.pontos.append(pt)
        if len(self.imagem.pontos) == 4:
            self.calibrando = False
            self._salvar_pontos()
        self.imagem.update()
        self._texto()

    def _salvar_pontos(self):
        if len(self.imagem.pontos) == 4:
            self._pontos_calib, self._conferida = list(self.imagem.pontos), True
            self.settings.setValue("camera/pontos", json.dumps(self.imagem.pontos))
            arq = self._arquivo_ref()
            os.makedirs(os.path.dirname(arq), exist_ok=True)
            self.settings.setValue("camera/com_foto", self.imagem.quadro.save(arq, "JPG", 92))
            self.settings.setValue("camera/marcas", bool(self.por_marcas.currentIndex()))
            if self.view.fundo_camera is not None:
                self._fundo_de(self.imagem.quadro)  # cantos ajustados: o fundo endireita na hora

    def _fundo_de(self, q):
        t = None if q.isNull() else transformacao(self.imagem.pontos, q.width(), q.height(), g.BED_W, g.BED_H,
                                                  bool(self.por_marcas.currentIndex()))
        if t is not None:
            self._por_fundo((q, t))
        return t is not None

    def usar_como_fundo(self):
        if not self._fundo_de(self.imagem.quadro.copy()):
            QMessageBox.information(self, "Câmera", "Precisa da imagem da câmera e da calibração (4 cantos).")

    def criar_marcas(self):
        """Põe as marcas na aba aberta, numa camada livre de linha fraca (só risca), e já escolhe calibrar por elas."""
        w = self.parent()
        usadas = w.used_layers()[0] | {c.id for c in w.layers}
        lid = next((i for i in reversed(cm.IDS) if i not in usadas), cm.IDS[-1])
        w._trocar_por_caminhos([], [(caminho_marcas(g.BED_W, g.BED_H), "Marcas da câmera", lid)], "Marcas da câmera")
        c = w.layer(lid)
        if c is not None:
            w.layers[w.layers.index(c)] = cm.alterar(c, nome=CAMADA_MARCAS, modo="linha", velocidade_mm_min=1500.0,
                                                     potencia_max=40, passadas=1, saida=True)
            w._refresh_layers()
        self.por_marcas.setCurrentIndex(1)
        self.aviso.setText("Marcas criadas na camada \"" + CAMADA_MARCAS + "\". Grave numa chapa que cubra a mesa "
                           "(origem absoluta), não mexa nela e clique nos centros das 4 cruzes. " + DICA)

    def tirar_fundo(self):
        self._por_fundo(None)
        if not self.isVisible():
            self._parar()

    def _por_fundo(self, fundo):
        self.view.fundo_camera = fundo
        self.view.resetCachedContent()
        self.view.viewport().update()
