"""
Entry point for the GATE PYQ Viewer desktop app.

    python main.py
"""

import sys
import traceback

from core.logging_setup import LOG_PATH, setup_logging

logger = setup_logging()


def _install_global_exception_handler():
    """
    Catches anything that slips past normal error handling and (a) logs
    it to ~/.gate_pdf_tracker/logs/app.log and (b) shows a dialog instead
    of the app just silently vanishing -- which is exactly what happens
    to an unhandled exception in a --windowed PyInstaller build with no
    visible console.
    """
    from PySide6.QtWidgets import QMessageBox

    def handle_exception(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return

        tb_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logger.error("Unhandled exception:\n%s", tb_text)

        try:
            box = QMessageBox()
            box.setIcon(QMessageBox.Icon.Critical)
            box.setWindowTitle("Something went wrong")
            box.setText(
                "GATE PYQ Viewer hit an unexpected error and may not behave "
                "correctly from here on. Your tracked progress is stored "
                "separately in SQLite and should be unaffected -- consider "
                "restarting the app.\n\n"
                f"Details were logged to:\n{LOG_PATH}"
            )
            box.setDetailedText(tb_text)
            box.exec()
        except Exception:
            # If Qt itself is what's broken, at least the log file has it.
            pass

    sys.excepthook = handle_exception


def main():
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    _install_global_exception_handler()

    from ui.main_window import MainWindow
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
