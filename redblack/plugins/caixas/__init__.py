"""Plugin Gerador de caixas: largura × altura × profundidade, encaixe de dedos, textos por face e prévia 3D."""

NOME = "Gerador de caixas…"


def registrar(janela, menu):
    from .janela import JanelaCaixas
    estado = {"janela": None}

    def abrir():
        if estado["janela"] is None:
            estado["janela"] = JanelaCaixas(janela, janela)
        w = estado["janela"]
        w.show()
        w.raise_()
        w.activateWindow()
        return w

    acao = menu.addAction(NOME)
    acao.setToolTip("Caixa com encaixe de dedos a partir das medidas, com textos e prévia 3D")
    acao.triggered.connect(abrir)
    janela.plugin_caixas = {"abrir": abrir, "estado": estado}
