import logging
import os
import sys
import tempfile
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from tutor_app.storage import Storage
from tutor_app.ui.styles import build_app_style, is_compact_screen
from tutor_app.window import MainWindow


def _setup_logging(smoke_test: bool) -> Path:
    log_file = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "LopHocNho" / "app.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        encoding="utf-8",
        format="%(asctime)s %(levelname)s %(message)s",
    )

    def _excepthook(exc_type, exc, tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc, tb)
            return
        logging.error("Lỗi không xử lý", exc_info=(exc_type, exc, tb))
        if not smoke_test and QApplication.instance() is not None:
            QMessageBox.critical(
                None,
                "Lỗi không mong muốn",
                f"{exc}\n\nChi tiết nhật ký: {log_file}",
            )

    sys.excepthook = _excepthook
    return log_file
def _app_icon() -> QIcon:
    if getattr(sys, "frozen", False) or "__compiled__" in globals():
        root = Path(sys.executable).resolve().parent
    else:
        root = Path(__file__).resolve().parent
    for name in ("lop_hoc_nho.png", "lop_hoc_nho.ico"):
        candidate = root / "assets" / name
        if candidate.exists():
            return QIcon(str(candidate))
    return QIcon()

def main() -> int:
    smoke_test = "--smoke-test" in sys.argv[1:]
    smoke_dir = None
    try:
        if smoke_test:
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
            smoke_dir = tempfile.TemporaryDirectory(prefix="lophocnho_smoke_")
            os.environ["LOPHOCNHO_DB_PATH"] = str(Path(smoke_dir.name) / "smoke.sqlite3")

        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
        app = QApplication(sys.argv[:1])
        icon = _app_icon()
        if not icon.isNull():
            app.setWindowIcon(icon)
        app.setApplicationName("Lớp học nhỏ")
        app.setOrganizationName("LopHocNho")
        app.setStyleSheet(build_app_style(is_compact_screen(app.primaryScreen())))
        _setup_logging(smoke_test)

        window = MainWindow(Storage())
        window.show()

        if smoke_test:
            app.processEvents()
            window.close()
            return 0

        return app.exec()
    finally:
        if smoke_dir is not None:
            smoke_dir.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())