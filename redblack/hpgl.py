"""Importa HPGL/PLT (plotters de recorte): PU, PD, PA, PR, SP e CI. 40 unidades = 1 mm, Y para cima."""
import os
import re

from PySide6.QtCore import QPointF
from PySide6.QtGui import QPainterPath, QTransform

from .importar_svg import Resultado, numbers

UNIDADES_MM = 40.0
MAX_BYTES = 50 * 1024 * 1024
_CMD = re.compile(r"([A-Za-z]{2})([^A-Za-z;]*);?")
_ROTULO = re.compile(r"LB[^\x03]*\x03?")  # texto livre até ETX: não pode ser lido como comando
_SEM_DESENHO = {"IN", "DF", "SP", "VS", "FS", "LT", "PW", "IP", "SC", "RO", "PG", "WU", "CO", "DT", "IW", "AP"}


class HpglInvalido(Exception):
    """Arquivo não pode ser importado; mensagem exibida ao usuário."""


def load(caminho, altura_mesa) -> Resultado:
    if os.path.getsize(caminho) > MAX_BYTES:
        raise HpglInvalido("Arquivo HPGL grande demais.")
    with open(caminho, "rb") as f:
        texto = f.read().decode("latin-1")
    res, paths = Resultado(), []
    texto, rotulos = _ROTULO.subn("", texto)
    if rotulos:
        res.ignorados["LB (texto)"] += rotulos
    x = y = 0.0
    baixo, relativo, atual = False, False, None
    reconhecidos = 0

    for cmd, args in _CMD.findall(texto):
        cmd = cmd.upper()
        nums = numbers(args)
        if cmd in ("PU", "PD", "PA", "PR"):
            reconhecidos += 1
            if cmd in ("PA", "PR"):
                relativo = cmd == "PR"
            else:
                baixo = cmd == "PD"
                if not baixo:
                    atual = None
            for a, b in zip(nums[::2], nums[1::2]):
                nx, ny = (x + a, y + b) if relativo else (a, b)
                if baixo:
                    if atual is None:
                        atual = QPainterPath(QPointF(x, y))
                        paths.append(atual)
                    atual.lineTo(nx, ny)
                x, y = nx, ny
        elif cmd == "CI" and nums and nums[0] > 0:
            reconhecidos += 1
            p = QPainterPath()
            p.addEllipse(QPointF(x, y), nums[0], nums[0])
            paths.append(p)
        elif cmd == "PE":  # traço compactado: as letras dos dados virariam comandos falsos
            raise HpglInvalido("Este PLT usa traços compactados (PE), que o RedBlack não lê. Exporte em HPGL comum.")
        elif cmd in ("SC", "RO", "IP") and nums:
            res.avisos.append(f"Comando {cmd} (escala/giro) ignorado: confira o tamanho.")
        elif cmd not in _SEM_DESENHO:
            res.ignorados[cmd] += 1
    if not reconhecidos:
        raise HpglInvalido("Não parece um arquivo HPGL/PLT (nenhum comando PU/PD/PA).")
    k = 1 / UNIDADES_MM
    tf = QTransform(k, 0, 0, -k, 0, altura_mesa)
    res.objetos = [(f"Traço {i}", tf.map(p)) for i, p in enumerate(paths, 1)]
    return res
