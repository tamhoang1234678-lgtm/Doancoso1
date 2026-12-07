import logging
import sqlite3
from datetime import date

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .ui.common import guarded
from .ui.pages.attendance import AttendancePage, StatusSelectButton
from .ui.pages.classes import ClassesPage
from .ui.pages.dashboard import DashboardPage
from .ui.pages.students import StudentsPage
from .ui.pages.tuition import TuitionPage
from .ui.styles import APP_STYLE

__all__ = ["APP_STYLE", "MainWindow", "StatusSelectButton", "guarded"]


class MainWindow(QMainWindow):
    NAV_ITEMS = [("Tổng quan", "⊞"), ("Học sinh", "♟"), ("Lớp học", "▦"), ("Điểm danh", "✔"), ("Học phí", "₫")]

    def __init__(self, storage):
        super().__init__()
        self.storage = storage
        try:
            self.storage.auto_backup()
            self.storage.ensure_month_charges(date.today().strftime("%Y-%m"))
        except (ValueError, sqlite3.Error, OSError):
            logging.exception("Không thể chạy sao lưu tự động hoặc khởi tạo công nợ tháng hiện tại")

        self.setWindowTitle("Lớp học nhỏ · Quản lý lớp học & học phí")
        self.resize(1240, 790)
        self.setMinimumSize(980, 640)
        root = QWidget()
        self.setCentralWidget(root)
        self.menuBar().setNativeMenuBar(False)
        data_menu = self.menuBar().addMenu("Dữ liệu")
        backup_action = data_menu.addAction("Sao lưu dữ liệu…")
        backup_action.triggered.connect(self.backup_database)

        restore_action = data_menu.addAction("Khôi phục từ bản sao lưu…")
        restore_action.triggered.connect(self.restore_database)

        data_menu.addSeparator()
        open_dir_action = data_menu.addAction("Mở thư mục dữ liệu")
        open_dir_action.triggered.connect(self.open_data_folder)

        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(215)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 26, 16, 20)
        side.setSpacing(8)

        brand = QLabel("Lớp học nhỏ")
        brand.setObjectName("brand")
        side.addWidget(brand)
        brand_sub = QLabel("Quản lý trung tâm dạy học")
        brand_sub.setObjectName("brandSub")
        side.addWidget(brand_sub)
        side.addSpacing(22)

        self.nav_buttons = []
        for index, (name, icon) in enumerate(self.NAV_ITEMS):
            button = QPushButton()
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setMinimumHeight(48)

            btn_layout = QHBoxLayout(button)
            btn_layout.setContentsMargins(14, 0, 14, 0)
            btn_layout.setSpacing(12)

            lbl_icon = QLabel(icon)
            lbl_icon.setFixedWidth(26)
            lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_icon.setStyleSheet("background: transparent; font-size: 19px; font-weight: 400; color: inherit;")
            lbl_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

            lbl_text = QLabel(name)
            lbl_text.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            lbl_text.setStyleSheet("background: transparent; font-size: 15px; font-weight: 400; color: inherit;")
            lbl_text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

            btn_layout.addWidget(lbl_icon)
            btn_layout.addWidget(lbl_text, 1)

            button.clicked.connect(lambda checked=False, page=index: self.show_page(page))
            side.addWidget(button)
            self.nav_buttons.append(button)
        side.addStretch(1)

        self.stack = QStackedWidget()
        self.pages = [
            DashboardPage(storage),
            StudentsPage(storage),
            ClassesPage(storage),
            AttendancePage(storage),
            TuitionPage(storage),
        ]
        for page in self.pages:
            self.stack.addWidget(page)

        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.show_page(0)

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        for button_index, button in enumerate(self.nav_buttons):
            button.setChecked(button_index == index)
        self.pages[index].refresh()

    @guarded
    def backup_database(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Sao lưu dữ liệu", "lop_hoc_nho_backup.sqlite3", "SQLite database (*.sqlite3 *.db)"
        )
        if not path:
            return
        self.storage.backup_to(path)
        QMessageBox.information(self, "Đã sao lưu", f"Bản sao lưu đã được lưu tại:\n{path}")

    @guarded
    def restore_database(self):
        default_dir = str(self.storage.path.parent)
        path, _ = QFileDialog.getOpenFileName(
            self, "Khôi phục từ bản sao lưu", default_dir, "SQLite database (*.sqlite3 *.db)"
        )
        if not path:
            return
        reply = QMessageBox.question(
            self,
            "Xác nhận khôi phục dữ liệu",
            "Dữ liệu hiện tại sẽ được thay thế bằng bản sao lưu đã chọn.\n"
            "(Hệ thống sẽ tự động tạo một bản sao lưu dự phòng trước khi ghi đè).\n\n"
            "Bạn có chắc chắn muốn tiếp tục không?",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.storage.restore_from(path)
        self.pages[self.stack.currentIndex()].refresh()
        QMessageBox.information(
            self,
            "Đã khôi phục dữ liệu",
            "Khôi phục bản sao lưu thành công.\nVui lòng khởi động lại ứng dụng để làm mới toàn bộ phiên làm việc.",
        )

    def open_data_folder(self):
        data_dir = self.storage.path.parent
        data_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir)))