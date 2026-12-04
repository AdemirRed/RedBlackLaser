"""Teste de precisão e continuidade (só gravação, chapa de sacrifício) — acha QUANDO e EM QUAL EIXO a máquina perde passo.

Como funciona (vernier, leitura de 0,1 mm):
  * C00, logo no começo, grava a RÉGUA BASE em 5 lugares (4 cantos + centro): para o X, 25 traços verticais longos a
    cada 1,0 mm; para o Y, 25 traços horizontais longos a cada 1,0 mm. O traço do zero é mais comprido.
  * Depois, 7 RODADAS de marcas (C01…C07). Cada rodada grava, ao lado dos traços da base, uma fileira de tracinhos a
    cada 0,9 mm (o vernier), com o tracinho do zero em "T". A fileira 1 sai logo depois da base (tem que ler 0,0).
  * Entre uma rodada e outra, um BLOCO DE ESFORÇO (C10…C15), cada um num lugar da chapa e de um jeito:
      1 varredura em X 2000 mm/min · 2 varredura em Y 2000 · 3 centenas de quadradinhos (muitos saltos G0)
      4 varredura em X RÁPIDA 4000 · 5 círculos e zigue-zague contínuos · 6 hachura cruzada X+Y.
  * Leitura de cada fileira: mm inteiros = traço da base logo antes do "T"; décimos = número do tracinho (contando a
    partir do T) que fica ALINHADO com um traço da base. Fileira k marcada com k pontinhos na ponta.
    Se a fileira k leu 0 e a k+1 deslocou, o passo foi perdido no bloco de esforço k, no eixo daquela régua.

Executar:  python tools/projetos/teste_precisao.py [saida.rbl]
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from PySide6.QtCore import QRectF  # noqa: E402
from PySide6.QtGui import QPainterPath  # noqa: E402

from redblack import camadas as cm  # noqa: E402
from redblack import objetos as ob  # noqa: E402
from redblack import projeto as pj  # noqa: E402

N_BASE = 12          # base: traços de -12 a +12 mm
RODADAS = 7          # fileiras de vernier (a 1ª logo depois da base)
TIQUE = 2.0          # comprimento dos traços (base e vernier)
FOLGA = 0.25         # entre a faixa da base e a do vernier
PASSO_FILEIRA = 2 * TIQUE + FOLGA + 1.4
# canto superior esquerdo de cada lugar de medição (mm do desenho; Y para baixo)
# régua do X em cima, a do Y logo abaixo (DY_REGUA_Y)
LUGARES = {"canto sup. esq.": (15, 12), "canto sup. dir.": (318, 12), "centro": (162, 150),
           "canto inf. esq.": (15, 280), "canto inf. dir.": (318, 280)}
DY_REGUA_Y = 45


def _seg(p, x0, y0, x1, y1):
    p.moveTo(x0, y0)
    p.lineTo(x1, y1)


def _ponto(p, x, y, r=0.35):
    p.addRect(QRectF(x - r, y - r, 2 * r, 2 * r))


def _regua(mapa):
    """Vernier em coordenadas locais (u = ao longo da escala, v = de uma fileira para a outra); `mapa(u, v)` -> (x, y).
    Cada fileira k: faixa da BASE (traços a cada 1,0 mm, gravada no começo) e, encostada nela, a faixa do VERNIER
    (traços a cada 0,9 mm, gravada na rodada k). Lado a lado, sem sobrepor: dá para ver qual par alinha."""
    base, fileiras = QPainterPath(), []

    def seg(p, u0, v0, u1, v1):
        _seg(p, *mapa(u0, v0), *mapa(u1, v1))

    for k in range(RODADAS):
        v0 = k * PASSO_FILEIRA
        for i in range(-N_BASE, N_BASE + 1):  # zero e múltiplos de 5 mais compridos, para o lado oposto ao vernier
            extra = 1.0 if i == 0 else (0.5 if i % 5 == 0 else 0.0)
            seg(base, i, v0 - extra, i, v0 + TIQUE)
        f = QPainterPath()
        va = v0 + TIQUE + FOLGA
        for j in range(-N_BASE - 1, N_BASE + 2):
            seg(f, j * 0.9, va, j * 0.9, va + TIQUE)
            if j == 0:  # o zero do vernier em "T"
                seg(f, -0.45, va + TIQUE, 0.45, va + TIQUE)
        for d in range(k + 1):  # k+1 pontinhos = número da fileira
            _ponto(f, *mapa(-N_BASE - 2.0 - d * 1.1, va))
        fileiras.append(f)
    return base, fileiras


def regua_x(sx, sy):
    """Mede o X: traços em pé. Devolve (base, [fileiras])."""
    cx = sx + N_BASE + 2 + RODADAS * 1.1
    return _regua(lambda u, v: (cx + u, sy + 1.0 + v))


def regua_y(sx, sy):
    """Mede o Y: a mesma régua deitada."""
    cy = sy + N_BASE + 2 + RODADAS * 1.1
    return _regua(lambda u, v: (sx + 1.0 + v, cy + u))


def retangulo(x, y, w, h):
    p = QPainterPath()
    p.addRect(QRectF(x, y, w, h))
    return p


def esforcos():
    """6 blocos (path, descrição) em áreas que não encostam nas réguas."""
    quad = QPainterPath()  # 3: muitos saltos — quadradinhos de 2 mm a cada 6 mm
    for i in range(20):
        for j in range(8):
            quad.addRect(QRectF(22 + i * 6.0, 106 + j * 6.0, 2.0, 2.0))
    circ = QPainterPath()  # 5: contínuo — círculos concêntricos + zigue-zague longo
    for d in range(6, 52, 4):
        circ.addEllipse(QRectF(250 - d / 2, 132 - d / 2, d, d))
    circ.moveTo(80, 305)
    for i in range(1, 60):
        circ.lineTo(80 + i * 3.4, 305 - (20 if i % 2 else 0))
    return [(retangulo(75, 15, 95, 62), "varredura X 2000"), (retangulo(210, 15, 95, 62), "varredura Y 2000"),
            (quad, "quadradinhos (saltos)"), (retangulo(212, 238, 95, 40), "varredura X rápida 4000"),
            (circ, "círculos e zigue-zague"), (retangulo(70, 238, 85, 40), "hachura cruzada")]


def camadas():
    # potências para MARCAR o MDF cru nessa máquina (dono: 2000 mm/min a 20 % não marca; regra de gravação 2000/35 %)
    marca = dict(modo="linha", velocidade_mm_min=1000.0, potencia_max=30.0, passadas=1, air=True)
    enche = dict(modo="preenchimento", passadas=1, intervalo_mm=0.5, air=True)
    esf = [cm.alterar(cm.Camada("C10", "Esforço 1: varredura X 2000"), velocidade_mm_min=2000.0,
                      potencia_max=40.0, **enche),
           cm.alterar(cm.Camada("C11", "Esforço 2: varredura Y 2000"), velocidade_mm_min=2000.0,
                      potencia_max=40.0, angulo_graus=90.0, **enche),
           cm.alterar(cm.Camada("C12", "Esforço 3: quadradinhos (muitos saltos)"), modo="linha",
                      velocidade_mm_min=3000.0, potencia_max=40.0, passadas=1, air=True),
           cm.alterar(cm.Camada("C13", "Esforço 4: varredura X rápida 4000"), velocidade_mm_min=4000.0,
                      potencia_max=70.0, **enche),
           cm.alterar(cm.Camada("C14", "Esforço 5: círculos e zigue-zague"), modo="linha",
                      velocidade_mm_min=1500.0, potencia_max=30.0, passadas=1, air=True),
           cm.alterar(cm.Camada("C15", "Esforço 6: hachura cruzada X+Y"), velocidade_mm_min=2000.0,
                      potencia_max=40.0, hachura_cruzada=True, **dict(enche, intervalo_mm=0.8))]
    out = [cm.alterar(cm.Camada("C00", "Régua base (começo)"), **marca)]
    for k in range(RODADAS):
        out.append(cm.alterar(cm.Camada(f"C{k + 1:02d}", f"Fileira {k + 1} do vernier"), **marca))
        if k < len(esf):
            out.append(esf[k])
    return out


NOTAS = ("TESTE DE PRECISÃO — chapa de sacrifício cobrindo a mesa, só grava. Referencie ($H) antes; origem normal "
         "(não 'começar daqui').\nLeitura: em cada régua, mm inteiros = traço da base logo antes do 'T' (à esquerda na régua em pé, acima na deitada); décimos = o "
         "tracinho que alinha com a base (1º depois do T = 0,1 mm). Fileira k = k pontinhos. Régua de traços em pé "
         "mede o X; deitada mede o Y.\nFileira 1 tem que ler 0. Onde começar a deslocar, o erro aconteceu no bloco "
         "de esforço anterior (1 X 2000 · 2 Y 2000 · 3 saltos · 4 X 4000 · 5 círculos · 6 cruzada).\n"
         "Círculos do bloco 5: emenda aberta ou desalinhada = passo perdido durante o círculo.\n"
         "Para testar o 'Referenciar a cada 10 min', rode uma vez com ele marcado: a fileira depois do $H mostra se "
         "a origem mudou.")


def gerar(destino):
    snaps = []
    bases, fileiras = QPainterPath(), [QPainterPath() for _ in range(RODADAS)]
    for _nome, (sx, sy) in LUGARES.items():
        for b, fs in (regua_x(sx, sy), regua_y(sx, sy + DY_REGUA_Y)):
            bases.addPath(b)
            for k, f in enumerate(fs):
                fileiras[k].addPath(f)
    snaps.append(ob.Shape(bases, "Régua base (5 lugares, X e Y)", "C00", cm.cor("C00")).snapshot())
    for k, f in enumerate(fileiras):
        lid = f"C{k + 1:02d}"
        snaps.append(ob.Shape(f, f"Fileira {k + 1} do vernier", lid, cm.cor(lid)).snapshot())
    for k, (p, desc) in enumerate(esforcos()):
        lid = f"C{10 + k}"
        snaps.append(ob.Shape(p, f"Esforço {k + 1}: {desc}", lid, cm.cor(lid)).snapshot())
    pj.save(destino, tuple(snaps), camadas(), notas=NOTAS, nomes_paginas=["Teste de precisão (só grava)"])
    return snaps


def _conferir():
    """Nada encosta: cada régua e cada bloco de esforço em área própria, tudo dentro de 2..363 × 2..368."""
    caixas = []  # (grupo, retângulo): dentro do mesmo grupo pode encostar (círculos concêntricos)
    for n, (sx, sy) in LUGARES.items():
        for e, (b, fs) in enumerate((regua_x(sx, sy), regua_y(sx, sy + DY_REGUA_Y))):
            r = b.boundingRect()
            for f in fs:
                r = r.united(f.boundingRect())
            caixas.append(((n, e), r.adjusted(-1.0, -1.0, 1.0, 1.0)))
    caixas += [(d, q.boundingRect()) for p, d in esforcos() for q in p.toSubpathPolygons()]
    for i, (ga, a) in enumerate(caixas):
        assert QRectF(2, 2, 361, 366).contains(a), a
        for gb, b in caixas[i + 1:]:
            assert ga == gb or not a.intersects(b), (ga, gb, a, b)
    assert abs(math.fsum([0.9] * 10) - 9.0) < 1e-9


if __name__ == "__main__":
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    _conferir()
    saida = sys.argv[1] if len(sys.argv) > 1 else r"F:\Downloads\TESTE_precisao_continuidade_RedBlack.rbl"
    gerar(saida)
    print("salvo", saida)
    os._exit(0)
