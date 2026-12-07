import logging
import sqlite3
from datetime import date

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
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
from .ui.styles import APP_STYLE, is_compact_screen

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
        compact = is_compact_screen()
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
        sidebar.setFixedWidth(186 if compact else 210)
        side = QVBoxLayout(sidebar)
        if compact:
            side.setContentsMargins(12, 16, 12, 14)
            side.setSpacing(5)
        else:
            side.setContentsMargins(16, 22, 16, 18)
            side.setSpacing(8)

        brand = QLabel("Lớp học nhỏ")
        brand.setObjectName("brand")
        side.addWidget(brand)
        brand_sub = QLabel("Quản lý trung tâm dạy học")
        brand_sub.setObjectName("brandSub")
        side.addWidget(brand_sub)
        side.addSpacing(14 if compact else 20)

        self.nav_buttons = []
        nav_height = 40 if compact else 46
        icon_px = 17 if compact else 19
        text_px = 13.5 if compact else 14.5
        for index, (name, icon) in enumerate(self.NAV_ITEMS):
            button = QPushButton()
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setMinimumHeight(nav_height)

            btn_layout = QHBoxLayout(button)
            btn_layout.setContentsMargins(10 if compact else 14, 0, 10 if compact else 14, 0)
            btn_layout.setSpacing(10 if compact else 12)

            lbl_icon = QLabel(icon)
            lbl_icon.setFixedWidth(22 if compact else 26)
            lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_icon.setStyleSheet(
                f"background: transparent; font-size: {icon_px}px; font-weight: 400; color: inherit;"
            )
            lbl_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

            lbl_text = QLabel(name)
            lbl_text.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            lbl_text.setStyleSheet(
                f"background: transparent; font-size: {text_px}px; font-weight: 400; color: inherit;"
            )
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
        self._fit_to_screen()

    def _fit_to_screen(self):
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            self.setMinimumSize(840, 500)
            self.resize(1160, 680)
            return
        avail = screen.availableGeometry()
        frame_w = 16
        frame_h = 44
        min_w = min(840, max(640, avail.width() - frame_w - 16))
        min_h = min(500, max(420, avail.height() - frame_h - 16))
        self.setMinimumSize(min_w, min_h)

        target_w = min(1240, max(min_w, avail.width() - frame_w - 24))
        target_h = min(760, max(min_h, avail.height() - frame_h - 16))
        self.resize(target_w, target_h)

        x = avail.x() + max(0, (avail.width() - target_w - frame_w) // 2)
        y = avail.y() + max(0, (avail.height() - target_h - frame_h) // 2)
        self.move(x, y)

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