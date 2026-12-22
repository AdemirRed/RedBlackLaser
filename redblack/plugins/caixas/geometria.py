"""Caixa com encaixe de dedos (finger joint): 6 (ou 5, sem tampa) painéis a partir das medidas EXTERNAS.

Cada painel é desenhado na mesa (mm, Y para baixo, canto superior esquerdo em 0,0). Numa aresta entre dois
painéis, um fica com os dedos pares e o outro com os ímpares (número ímpar de dedos: as duas pontas iguais).
A base e a tampa ficam com os cantos; frente/trás com os dedos das quinas verticais. `ajuste` alarga cada
dedo (compensa a queima do laser): 0,1–0,2 mm costuma dar encaixe justo.
"""
from dataclasses import dataclass

from PySide6.QtCore import QRectF
from PySide6.QtGui import QPainterPath

# painel: nome, (largura, altura) em função de (W, D, H), arestas (topo, direita, baixo, esquerda):
# True = fica com o dedo 0 (pontas), False = rasga o dedo 0, None = aresta lisa
FACES = ("Base", "Tampa", "Frente", "Trás", "Esquerda", "Direita")


@dataclass(frozen=True)
class Caixa:
    largura: float = 100.0      # X (mm, externo)
    altura: float = 60.0        # Z
    profundidade: float = 80.0  # Y
    espessura: float = 3.0
    dedo: float = 10.0          # largura aproximada de cada dedo
    ajuste: float = 0.1         # quanto cada dedo fica mais largo (kerf)
    tampa: bool = True

    def erros(self) -> list:
        e = []
        t = self.espessura
        if not 0.5 <= t <= 20:
            e.append("espessura entre 0,5 e 20 mm")
        for nome, v in (("largura", self.largura), ("altura", self.altura), ("profundidade", self.profundidade)):
            if not 4 * t <= v <= 2000:
                e.append(f"{nome} entre {4 * t:g} e 2000 mm")
        if self.dedo < 2 * t:
            e.append("dedo com pelo menos 2× a espessura")
        if not 0 <= self.ajuste <= t / 4:
            e.append("ajuste entre 0 e 1/4 da espessura")
        return e

    def medidas(self, face):
        W, D, H = self.largura, self.profundidade, self.altura
        topo = (False if self.tampa else None)
        return {"Base": (W, D, (True, True, True, True)),
                "Tampa": (W, D, (True, True, True, True)),
                "Frente": (W, H, (topo, True, False, True)),
                "Trás": (W, H, (topo, True, False, True)),
                "Esquerda": (D, H, (topo, False, False, False)),
                "Direita": (D, H, (topo, False, False, False))}[face]

    def faces(self):
        return [f for f in FACES if self.tampa or f != "Tampa"]


def n_dedos(comprimento, dedo) -> int:
    n = max(3, int(round(comprimento / dedo)))
    return n if n % 2 else n - 1


def painel(c: Caixa, face) -> QPainterPath:
    w, h, arestas = c.medidas(face)
    t, aj = c.espessura, c.ajuste
    p = QPainterPath()
    p.addRect(QRectF(0, 0, w, h))
    for lado, fica0 in enumerate(arestas):
        if fica0 is None:
            continue
        L = w if lado in (0, 2) else h
        n = n_dedos(L, c.dedo)
        for i in range(n):
            if (i % 2 == 0) == fica0:
                continue  # dedo que fica
            a = -1.0 if i == 0 else i * L / n + aj / 2
            b = L + 1.0 if i == n - 1 else (i + 1) * L / n - aj / 2
            r = {0: QRectF(a, -1, b - a, t + 1), 2: QRectF(a, h - t, b - a, t + 1),
                 1: QRectF(w - t, a, t + 1, b - a), 3: QRectF(-1, a, t + 1, b - a)}[lado]
            rasgo = QPainterPath()
            rasgo.addRect(r)
            p = p.subtracted(rasgo)
    return p.simplified()


def area(path: QPainterPath) -> float:
    s = 0.0
    for q in path.toFillPolygons():
        pts = [(q[i].x(), q[i].y()) for i in range(q.size())]
        s += abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))) / 2
    return s


# posição 3D do painel (face externa): origem, eixo u, eixo v, normal para dentro. X largura, Y fundo, Z cima.
def eixos(c: Caixa, face):
    W, D, H = c.largura, c.profundidade, c.altura
    return {"Frente": ((0, 0, H), (1, 0, 0), (0, 0, -1), (0, 1, 0)),
            "Trás": ((W, D, H), (-1, 0, 0), (0, 0, -1), (0, -1, 0)),
            "Esquerda": ((0, D, H), (0, -1, 0), (0, 0, -1), (1, 0, 0)),
            "Direita": ((W, 0, H), (0, 1, 0), (0, 0, -1), (-1, 0, 0)),
            "Base": ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)),
            "Tampa": ((0, D, H), (1, 0, 0), (0, -1, 0), (0, 0, -1))}[face]
