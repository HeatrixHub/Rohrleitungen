# app.py (Startpunkt, lädt das Logging und schreibt Basisinfos)

import sys
from PyQt6.QtWidgets import QApplication
from ui.main_window import MainWindow
from logic.debug import setup_global_logging, log

def main():
    setup_global_logging()
    try:
        import PyQt6.QtCore as qc
        log(f"Starting app | PyQt={qc.PYQT_VERSION_STR} | Qt={qc.QT_VERSION_STR} | Python={sys.version.split()[0]}")
    except Exception:
        log("Starting app (PyQt version info unavailable)")
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    ret = app.exec()
    log(f"App exited with code {ret}")
    sys.exit(ret)

if __name__ == "__main__":
    main()