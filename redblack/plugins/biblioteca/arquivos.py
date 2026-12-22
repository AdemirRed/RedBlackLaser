"""O que fazer com um arquivo baixado: quais tipos importar e como abrir um ZIP com segurança."""
import os
import zipfile

IMPORTAVEIS = (".svg", ".dxf", ".pdf", ".ai", ".png", ".jpg", ".jpeg", ".bmp")
ACEITOS = IMPORTAVEIS + (".zip",)
MAX_ARQUIVOS_ZIP = 20
MAX_BYTES_ZIP = 100 * 1024 * 1024  # total descompactado


def extensao(nome: str) -> str:
    return os.path.splitext(nome)[1].lower()


def nome_livre(pasta: str, nome: str) -> str:
    """Caminho em `pasta` que ainda não existe (arquivo (2).svg, (3)…)."""
    base, ext = os.path.splitext(os.path.basename(nome) or "arquivo")
    caminho, k = os.path.join(pasta, base + ext), 2
    while os.path.exists(caminho):
        caminho, k = os.path.join(pasta, f"{base} ({k}){ext}"), k + 1
    return caminho


def extrair_zip(caminho: str, pasta: str) -> list:
    """Extrai só os arquivos importáveis (sem subpastas nem '..'), com limite de quantidade e tamanho.
    Devolve os caminhos extraídos."""
    out, total = [], 0
    with zipfile.ZipFile(caminho) as z:
        for info in z.infolist():
            nome = os.path.basename(info.filename.replace("\\", "/"))
            if info.is_dir() or not nome or extensao(nome) not in IMPORTAVEIS:
                continue
            total += info.file_size
            if total > MAX_BYTES_ZIP or len(out) >= MAX_ARQUIVOS_ZIP:
                break
            destino = nome_livre(pasta, nome)
            with z.open(info) as src, open(destino, "wb") as dst:
                dst.write(src.read(info.file_size + 1)[:info.file_size])
            out.append(destino)
    return out
