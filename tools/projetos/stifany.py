"""Stifany: porta-chaves 10 (foto 9×13) + porta-bonés Onda 04 — um projeto, uma aba por chapa de MDF 3 mm.

Os dois PDFs têm a página 2 em escala 1:1, cada um ocupando uma chapa de 365 × 365 mm quase toda (o painel do
porta-bonés tem 350 mm de largura): não cabem juntos numa chapa, então vão em 2 abas do mesmo .rbl.
Camadas (docs/COMO_CRIAR_PROJETOS.md): C04 pré-furos Ø1,5 dos ganchos (verde no PDF), C02 furos de parede e a
janela da foto, C01 contornos por último. Corte 630 mm/min, 85 %, 2 passadas.

Executar:  python tools/projetos/stifany.py [saida.rbl]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from PySide6.QtGui import QPainterPath, QTransform  # noqa: E402

from redblack import camadas as cm  # noqa: E402
from redblack import importar_pdf as pdfimp  # noqa: E402
from redblack import objetos as ob  # noqa: E402
from redblack import projeto as pj  # noqa: E402

PDF_CHAVES = r"F:\Downloads\Styfani_10_foto_9x13.pdf"
PDF_ONDA = r"F:\Downloads\Onda_04_projeto.pdf"
PAGINA = 1  # 2ª página: peças 1:1
PRE_FURO_MM = 1.5  # pedido do dono: Ø1,5 passante

# (largura, altura) -> nome da peça; furos pelo diâmetro
NOMES_CHAVES = {(200, 156): ("Frente (janela da foto)", "Fundo"), (34, 110): ("Guia",), (200, 29): ("Tira de reforço",),
                (46, 200): ("Espaçador",)}
NOMES_ONDA = {(350, 121): ("Painel onda",), (350, 44): ("Reforço traseiro",), (293, 78.3): ("Crista (cola na frente)",)}


def _fechado(p: QPainterPath):
    return all(abs(q.first().x() - q.last().x()) < 0.05 and abs(q.first().y() - q.last().y()) < 0.05
               for q in p.toSubpathPolygons())


def pecas(pdf, nomes, prefixo):
    """Objetos do PDF -> grupos por peça: contorno (C01) + o que está dentro dele (C02 furos/janela, C04 pré-furos)."""
    objs = [p for _n, p in pdfimp.load(pdf, PAGINA).objetos]
    for p in objs:
        assert _fechado(p), f"contorno aberto em {pdf}: {p.boundingRect()}"
    area = lambda p: p.boundingRect().width() * p.boundingRect().height()  # noqa: E731
    contornos = [p for p in objs if not any(o is not p and area(o) > area(p) and
                                            o.boundingRect().contains(p.boundingRect()) for o in objs)]
    contornos.sort(key=lambda p: (round(p.boundingRect().top() / 20), p.boundingRect().left()))
    snaps, usados, contagem = [], set(), {}
    for k, c in enumerate(contornos, 1):
        b = c.boundingRect()
        dentro = [p for p in objs if p is not c and b.contains(p.boundingRect())]
        chave = min(nomes, key=lambda wh: abs(wh[0] - b.width()) + abs(wh[1] - b.height()))
        assert abs(chave[0] - b.width()) < 2 and abs(chave[1] - b.height()) < 2, (pdf, b)
        opcoes = nomes[chave]
        if len(opcoes) == 2:  # frente (tem janela) × fundo
            nome = opcoes[0] if any(p.boundingRect().width() > 50 for p in dentro) else opcoes[1]
        else:
            contagem[chave] = contagem.get(chave, 0) + 1
            nome = opcoes[0] + (f" {contagem[chave]}" if sum(1 for o in contornos if abs(
                o.boundingRect().width() - chave[0]) < 1 and abs(o.boundingRect().height() - chave[1]) < 1) > 1 else "")
        itens = []
        pre = [p for p in dentro if p.boundingRect().width() < 2.5]
        furos = [p for p in dentro if p.boundingRect().width() >= 2.5]
        if pre:
            pre = [_diametro(p, PRE_FURO_MM) for p in pre]
            itens.append(ob.Shape(_junto(pre), f"{nome} — pré-furos Ø1,5 dos ganchos", "C04", cm.cor("C04")))
        if furos:
            itens.append(ob.Shape(_junto(furos), f"{nome} — furos/janela", "C02", cm.cor("C02")))
        itens.append(ob.Shape(c, f"{nome} — contorno", "C01", cm.cor("C01")))
        g = ob.group(itens)
        g.name = f"{prefixo}{k} {nome}"
        snaps.append(g.snapshot())
        usados.update(id(p) for p in dentro)
    assert len(usados) + len(contornos) == len(objs), "sobrou desenho fora das peças"
    return snaps


def _diametro(p, d):
    """Mesmo centro, novo diâmetro (o PDF traz Ø1,6)."""
    b = p.boundingRect()
    k = d / b.width()
    t = QTransform().translate(b.center().x(), b.center().y()).scale(k, k).translate(-b.center().x(), -b.center().y())
    return t.map(p)


def _junto(ps):
    out = QPainterPath()
    for p in ps:
        out.addPath(p)
    return out


def camadas():
    corte = dict(modo="linha", velocidade_mm_min=630.0, potencia_max=85.0, potencia_min=0.0, passadas=2, air=True)
    return [cm.alterar(cm.Camada("C04", "Pré-furos Ø1,5 dos ganchos (confira com o parafuso)"), **corte),
            cm.alterar(cm.Camada("C02", "Furos de parede e janela da foto"), **corte),
            cm.alterar(cm.Camada("C01", "Contornos (por último)"), **corte)]


NOTAS = ("Stifany — MDF 3 mm, 2 chapas de 365 × 365 mm (uma por aba).\n"
         "Aba 1 — Porta-chaves 10 (foto 9×13): frente com janela 124 × 84, fundo, 2 guias, espaçador 200 × 46 "
         "e tira 200 × 29. Cole o espaçador rente à base do fundo, as guias acima dele junto às laterais, "
         "monte a seco, deslize a foto pelo topo e só então cole a frente.\n"
         "Aba 2 — Porta-bonés Onda 04: painel 350 mm, 2 reforços 350 × 44 (colados atrás, rente à base) "
         "e a crista colada na frente acompanhando a onda.\n"
         "Pré-furos Ø1,5 (C04): confira com o parafuso do gancho antes de cortar; desligue a C04 se for furar à mão.")


def gerar(destino):
    chaves = pecas(PDF_CHAVES, NOMES_CHAVES, "K")
    onda = pecas(PDF_ONDA, NOMES_ONDA, "B")
    pj.save(destino, tuple(chaves), camadas(), notas=NOTAS, paginas=[None, (tuple(onda), (), ())],
            pagina_atual=0, nomes_paginas=["Chapa 1 — Porta-chaves 10 (foto 9×13)", "Chapa 2 — Porta-bonés Onda 04"])
    return chaves, onda


if __name__ == "__main__":
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    saida = sys.argv[1] if len(sys.argv) > 1 else r"F:\Downloads\Stifany_porta_chaves_e_porta_bones_MDF_3mm.rbl"
    k, o = gerar(saida)
    print("salvo", saida, len(k), "peças porta-chaves,", len(o), "peças porta-bonés")
    os._exit(0)
