import sys
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from main_window import MainWindow
from ui_styles import APP_STYLESHEET


def _configure_platform_font(app: QApplication) -> None:
    if sys.platform == "win32":
        app.setFont(QFont("Segoe UI", 10))
    elif sys.platform == "darwin":
        app.setFont(QFont(".AppleSystemUIFont", 12))
    else:
        font = app.font()
        font.setPointSize(10)
        app.setFont(font)


def main() -> None:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("PromptToTask")
    app.setLayoutDirection(Qt.LeftToRight)

    _configure_platform_font(app)
    app.setStyleSheet(APP_STYLESHEET)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
