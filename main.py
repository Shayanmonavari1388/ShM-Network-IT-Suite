#!/usr/bin/env python3
"""Sh.M Network & IT Suite – entry point."""

from __future__ import annotations

import faulthandler
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_LOG_DIR = ROOT / "logs"
_LOG_DIR.mkdir(parents=True, exist_ok=True)
_CRASH_LOG = _LOG_DIR / "crash.log"
try:
    _fh = open(_CRASH_LOG, "a", encoding="utf-8")
    faulthandler.enable(file=_fh, all_threads=True)
except Exception:
    faulthandler.enable(all_threads=True)


def _write_crash(msg: str) -> None:
    try:
        with open(_CRASH_LOG, "a", encoding="utf-8") as f:
            f.write(msg)
            f.write("\n")
    except Exception:
        pass
    try:
        sys.stderr.write(msg + "\n")
    except Exception:
        pass


def _set_app_icon(app) -> None:
    try:
        from PySide6.QtGui import QIcon
        for name in ("resources/icons/app.ico", "resources/icons/app.png"):
            path = ROOT / name
            if path.is_file():
                app.setWindowIcon(QIcon(str(path)))
                break
    except Exception:
        pass


def _excepthook(exc_type, exc, tb) -> None:
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    _write_crash("\n===== UNCAUGHT EXCEPTION =====\n" + text)
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
        if QApplication.instance() is not None:
            QMessageBox.critical(
                None,
                "Sh.M Suite – Error",
                "An unexpected error occurred.\n\n"
                f"{exc_type.__name__}: {exc}\n\n"
                f"Details saved to:\n{_CRASH_LOG}",
            )
            return
    except Exception:
        pass
    sys.__excepthook__(exc_type, exc, tb)


def _safe_print(message: str) -> None:
    try:
        print(message, flush=True)
    except Exception:
        pass


def main() -> int:
    if "--version" in sys.argv[1:]:
        from app.core.version import __version__
        _safe_print(f"Sh.M Network & IT Suite {__version__}")
        return 0
        sys.excepthook = _excepthook
        _safe_print("Sh.M Network & IT Suite starting...")
    
        from PySide6.QtCore import Qt, qInstallMessageHandler, QtMsgType
        from PySide6.QtWidgets import QApplication, QMessageBox
    
        def _qt_msg(mode, context, message):
            if mode in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
                _write_crash(f"QT[{mode}]: {message} ({context.file}:{context.line})")
    
        try:
            qInstallMessageHandler(_qt_msg)
        except Exception:
            pass
    
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
    
        app = QApplication(sys.argv)
        _set_app_icon(app)
        app.setApplicationName("Sh.M Network & IT Suite")
        app.setOrganizationName("Sh.M")
        try:
            from app.core.version import __version__
            app.setApplicationVersion(__version__)
        except Exception:
            app.setApplicationVersion("3.4.0")
    
        try:
            from app.bootstrap import bootstrap
            bootstrap()
        except Exception:
            text = traceback.format_exc()
            _write_crash("BOOTSTRAP FAILED\n" + text)
            QMessageBox.critical(None, "Bootstrap failed", text[:2000])
            return 1
    
        from app.core.logging import get_logger
        logger = get_logger("main")
    
        try:
            from app.ui.main_window import MainWindow
            window = MainWindow()
            window.show()
        except Exception:
            text = traceback.format_exc()
            _write_crash("MAIN WINDOW FAILED\n" + text)
            logger.exception("MainWindow failed")
            QMessageBox.critical(None, "Startup failed", text[:2000])
            return 1
    
        logger.info("Application started")
        try:
            return app.exec()
        except Exception:
            _write_crash("EVENT LOOP FAILED\n" + traceback.format_exc())
            return 1
    

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        _write_crash("FATAL\n" + traceback.format_exc())
        raise
