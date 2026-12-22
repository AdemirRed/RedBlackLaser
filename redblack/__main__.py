import os
import sys

from PySide6.QtCore import QCoreApplication, QEvent, QLibraryInfo, Qt, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import texto
from .ui import theme
from .ui.main_window import MainWindow


def main() -> int:
    if getattr(sys, "frozen", False):  # instalado: nunca invisível, mesmo aberto por quem roda sem tela (Claude/Codex)
        os.environ.pop("QT_QPA_PLATFORM", None)
    QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)  # navegador da Biblioteca (QtWebEngine)
    app = QApplication(sys.argv)
    app.setApplicationName("RedBlack Laser")
    app.setWindowIcon(QIcon(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "app.ico")))
    # Botões padrão do Qt (OK/Cancelar, Salvar/Descartar) em português.
    tr = QTranslator(app)
    if tr.load("qtbase_pt_BR", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(tr)
    theme.apply(app)
    texto.carregar_fontes()  # fontes que vêm com o programa + as que o usuário acrescentou
    win = MainWindow()
    win.show()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args:  # python -m redblack projeto.rbl ("Abrir com" do Windows)
        win.open_path(args[0])
    else:
        win.restaurar_sessao()  # continua o último projeto (ou recupera o que não foi salvo)
    if "--orcamento" in sys.argv and getattr(win, "plugin_orcamento", None):  # abre direto no orçamento
        win.plugin_orcamento["abrir"]()
    codigo = app.exec()
    win.deleteLater()  # apagar a janela antes de o Python encerrar: senão o Qt às vezes caía ao fechar
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
