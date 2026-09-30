import os
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from tutor_app.storage import Storage
from tutor_app.window import APP_STYLE, MainWindow


def main() -> int:
    smoke_test = "--smoke-test" in sys.argv[1:]
    smoke_db = Path(os.environ.get("LOPHOCNHO_DB_PATH", Path.cwd() / ".lop_hoc_nho_smoke.sqlite3"))
    if smoke_test:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        os.environ["LOPHOCNHO_DB_PATH"] = str(smoke_db)
        smoke_db.unlink(missing_ok=True)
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
        smoke_db.unlink(missing_ok=True)
        return 0
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
