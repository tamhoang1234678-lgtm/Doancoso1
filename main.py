import os
import sys
import tempfile
from pathlib import Path

from PySide6.QtWidgets import QApplication

from tutor_app.storage import Storage
from tutor_app.window import APP_STYLE, MainWindow


def main() -> int:
    smoke_test = "--smoke-test" in sys.argv[1:]
    smoke_dir = None
    try:
        if smoke_test:
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
            smoke_dir = tempfile.TemporaryDirectory(prefix="lophocnho_smoke_")
            os.environ["LOPHOCNHO_DB_PATH"] = str(Path(smoke_dir.name) / "smoke.sqlite3")

        app = QApplication([sys.argv[0]])
        app.setApplicationName("Lớp học nhỏ")
        app.setOrganizationName("LopHocNho")
        app.setStyleSheet(APP_STYLE)

        window = MainWindow(Storage())
        window.show()

        if smoke_test:
            app.processEvents()
            window.close()
            app.processEvents()
            return 0

        return app.exec()
    finally:
        if smoke_dir is not None:
            smoke_dir.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())