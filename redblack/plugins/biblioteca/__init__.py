"""Plugin Biblioteca de modelos: navegador dentro do programa com sites de arquivos grátis para laser; o que for
baixado (SVG, DXF, PDF, imagem ou ZIP com eles) entra direto na página aberta."""
from PySide6.QtCore import QCoreApplication, Qt

NOME = "Biblioteca de modelos (sites grátis)…"


def registrar(janela, menu):
    estado = {"janela": None}

    def abrir():
        if not QCoreApplication.testAttribute(Qt.AA_ShareOpenGLContexts):
            janela.show_error("Biblioteca de modelos", "O navegador precisa que o programa seja aberto de novo.")
            return None
        if estado["janela"] is None:
            from .janela import JanelaBiblioteca
            estado["janela"] = JanelaBiblioteca(janela, janela)
        w = estado["janela"]
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    acao = menu.addAction(NOME)
    acao.setToolTip("Navegador com sites de arquivos grátis; baixou, já importa na página aberta")
    acao.triggered.connect(abrir)
    janela.plugin_biblioteca = {"abrir": abrir, "estado": estado}
