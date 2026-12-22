"""Porta-retrato Mama 15x21 (MDF 3 mm) -> 2 chapas LightBurn otimizadas, encaixes justos."""
import math, sys
import pymupdf as fitz

PDF, SAIDA = sys.argv[1], sys.argv[2]
K = 25.4 / 72
M = 2.0            # margem da peça até a borda da chapa
GAP = 1.5          # distância entre peças (corte separado)
RASGO_L, RASGO_C = 2.55, 15.7   # teste do dono 05/12/2026: 2,6 foi o mais justo; pediu 2,55
TESTE = [2.45, 2.5, 2.55, 2.6]   # pente de teste, da esquerda (canto chanfrado) para a direita

doc = fitz.open(PDF)

def flatten(items, tol=0.02):
    """Itens do PyMuPDF -> lista de subcaminhos (listas de pontos em mm, y para baixo)."""
    subs, cur = [], None
    for it in items:
        if it[0] == "re":
            r = it[1]; p = [(r.x0*K, r.y0*K), (r.x1*K, r.y0*K), (r.x1*K, r.y1*K), (r.x0*K, r.y1*K)]
            subs.append(p + [p[0]]); cur = None; continue
        if it[0] == "qu":
            q = it[1]; p = [(q.ul.x*K, q.ul.y*K), (q.ur.x*K, q.ur.y*K), (q.lr.x*K, q.lr.y*K), (q.ll.x*K, q.ll.y*K)]
            subs.append(p + [p[0]]); cur = None; continue
        a = (it[1].x*K, it[1].y*K)
        if cur is None or math.dist(cur[-1], a) > 1e-3:
            cur = [a]; subs.append(cur)
        if it[0] == "l":
            cur.append((it[2].x*K, it[2].y*K))
        elif it[0] == "c":
            p0, p1, p2, p3 = [(q.x*K, q.y*K) for q in it[1:5]]
            n = max(2, min(64, int((math.dist(p0, p1) + math.dist(p1, p2) + math.dist(p2, p3)) / 0.4)))
            for i in range(1, n + 1):
                t = i / n; u = 1 - t
                cur.append((u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0],
                            u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]))
    return [s for s in subs if len(s) > 2]

def rect(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]

def bbox(polys):
    xs = [p[0] for s in polys for p in s]; ys = [p[1] for s in polys for p in s]
    return min(xs), min(ys), max(xs), max(ys)

def mover(polys, dx, dy):
    return [[(x + dx, y + dy) for x, y in s] for s in polys]

# ---------- geometria do PDF (página 4 = frente+apoios, página 5 = fundo+tiras) ----------
d4, d5 = doc[3].get_drawings(), doc[4].get_drawings()
arte = flatten(d4[0]["items"])                       # preenchimento preto
janela = flatten(d4[1]["items"]); frente = flatten(d4[2]["items"])
apoio = flatten(d4[3]["items"])[0]                   # triângulo com 2 linguetas
fundo = flatten(d5[4]["items"])
rasgos_c = [((r[0] + r[2]) / 2, (r[1] + r[3]) / 2) for r in
            ([v*K for v in x["rect"]] for x in d5[:4])]

# ---------- miolo da janela: par de apoios encaixados + batente + pente de teste ----------
wx0, wy0, wx1, wy1 = bbox(janela)
ix0, iy0, ix1, iy1 = wx0 + GAP, wy0 + GAP, wx1 - GAP, wy1 - GAP
A, C = (262.0, 12.0), (350.0, 116.483)               # hipotenusa do apoio
mx, my = (A[0] + C[0]) / 2, (A[1] + C[1]) / 2
n = (C[1] - A[1], -(C[0] - A[0])); ln = math.hypot(*n); n = (n[0] / ln * 1.2, n[1] / ln * 1.2)
t2 = [(2*mx - x + n[0], 2*my - y + n[1]) for x, y in apoio]     # girado 180° e afastado 1,2 mm
par = [apoio, t2]
bx0, by0, bx1, by1 = bbox(par)
par = mover(par, ix0 - bx0, iy0 - by0)
bx0, by0, bx1, by1 = bbox(par)
batente = [rect(bx1 + GAP, iy0, 15, 152)]
pente = [[(ix0 + 4, by1 + GAP), (ix0 + 44, by1 + GAP), (ix0 + 44, by1 + GAP + 22), (ix0, by1 + GAP + 22),
          (ix0, by1 + GAP + 4), (ix0 + 4, by1 + GAP)]]       # canto chanfrado = lado esquerdo
pente_rasgos = [rect(ix0 + 7 + 10*i - w/2, by1 + GAP + (22 - RASGO_C)/2, w, RASGO_C) for i, w in enumerate(TESTE)]
assert bbox(batente)[2] <= ix1 and bbox(batente)[3] <= iy1 and bbox(pente)[3] <= iy1, "não coube no miolo"

# ---------- chapa 2: fundo com rasgos justos + 2 guias ao lado ----------
rasgos = [rect(cx - RASGO_L/2, cy - RASGO_C/2, RASGO_L, RASGO_C) for cx, cy in rasgos_c]
fx1 = bbox(fundo)[2]
guias = [rect(fx1 + GAP, 10, 14, 263), rect(fx1 + GAP + 14 + GAP, 10, 14, 263)]

# ---------- LightBurn ----------
def para_lb(polys, ox, oy):
    """mm do PDF (y p/ baixo) -> LightBurn (y p/ cima), canto da peça em (M, M)."""
    return [[(round(x - ox + M, 4), round(oy - y + M, 4)) for x, y in s] for s in polys]

def shape(poly, idx):
    v = "".join(f"V{x:g} {y:g}" for x, y in poly[:-1] if True) if math.dist(poly[0], poly[-1]) < 1e-3 else \
        "".join(f"V{x:g} {y:g}" for x, y in poly)
    npts = len(poly) - 1 if math.dist(poly[0], poly[-1]) < 1e-3 else len(poly)
    prim = "".join(f"L{i} {i+1}" for i in range(npts - 1)) + (f"L{npts-1} 0" if npts != len(poly) else "")
    return (f'    <Shape Type="Path" CutIndex="{idx}"><XForm>1 0 0 1 0 0</XForm>'
            f'<VertList>{v}</VertList><PrimList>{prim}</PrimList></Shape>\n')

def camada(idx, nome, prio, tipo="Cut", vel=630, pot=85, passes=2):
    extra = '<interval Value="0.1"/>' if tipo == "Scan" else ""
    return (f'    <CutSetting type="{tipo}"><index Value="{idx}"/><name Value="{nome}"/>'
            f'<minPower Value="0"/><maxPower Value="{pot}"/><maxPower2 Value="{pot}"/>'
            f'<speed Value="{vel/60:.4f}"/><numPasses Value="{passes}"/><priority Value="{prio}"/>{extra}</CutSetting>\n')

def gravar(nome, camadas, formas, ox, oy):
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<LightBurnProject AppVersion="2.2.01" FormatVersion="1" ' \
          'MaterialHeight="0" MirrorX="False" MirrorY="False">\n    <Thumbnail Source=""/>\n'
    xml += "".join(camadas)
    tudo = []
    for idx, polys in formas:
        lb = para_lb(polys, ox, oy); tudo += lb
        xml += "".join(shape(p, idx) for p in lb)
    xml += "</LightBurnProject>\n"
    open(f"{SAIDA}\\{nome}.lbrn2", "w", encoding="utf-8").write(xml)
    x0, y0, x1, y1 = bbox(tudo)
    return round(x1 + M, 1), round(y1 + M, 1)

ox, oy = bbox(frente)[0], bbox(frente)[3]
c1 = gravar("Mama_15x21_Chapa1_Frente", [
    camada(0, "Gravacao da arte (preenchimento)", 0, "Scan", 2000, 35, 1),
    camada(1, "Rasgos do pente de teste", 1),
    camada(2, "Pecas no miolo (apoios, batente, pente)", 2),
    camada(3, "Janela 144x204", 3),
    camada(4, "Contorno da frente (por ultimo)", 4)],
    [(0, arte), (1, pente_rasgos), (2, par + batente + pente), (3, janela), (4, frente)], ox, oy)
ox, oy = bbox(fundo)[0], bbox(fundo)[3]
c2 = gravar("Mama_15x21_Chapa2_Fundo", [
    camada(1, "Rasgos do fundo 2,55 x 15,7 (justos)", 1),
    camada(2, "Guias 14 x 263", 2),
    camada(3, "Contorno do fundo (por ultimo)", 3)],
    [(1, rasgos), (2, guias), (3, fundo)], ox, oy)
print("chapa1 mm", c1, "chapa2 mm", c2, "subcaminhos arte", len(arte))
