from datetime import date

from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QFileDialog,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .dialogs import ClassDialog, PaymentDialog, RosterDialog, StudentDialog


def money(value):
    return f"{int(value or 0):,} đ"


def make_table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.setAlternatingRowColors(True)
    return table


def put(table, row, col, value, data=None):
    item = QTableWidgetItem(str(value))
    if data is not None:
        item.setData(Qt.ItemDataRole.UserRole, data)
    table.setItem(row, col, item)
    return item


class Page(QWidget):
    def __init__(self, title, subtitle=""):
        super().__init__()
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(30, 26, 30, 24)
        self.layout.setSpacing(16)
        self.title = QLabel(title)
        self.title.setObjectName("pageTitle")
        self.layout.addWidget(self.title)
        if subtitle:
            label = QLabel(subtitle)
            label.setObjectName("muted")
            self.layout.addWidget(label)


class DashboardPage(Page):
    def __init__(self, storage):
        super().__init__("Tổng quan", "Tình hình lớp học và học phí của bạn.")
        self.storage = storage
        self.cards = []
        cards = QHBoxLayout()
        for title in ("Học sinh đang học", "Lớp đang mở", "Đã thu tháng này", "Còn cần thu"):
            card = QFrame()
            card.setObjectName("metricCard")
            card_layout = QVBoxLayout(card)
            small = QLabel(title)
            small.setObjectName("muted")
            value = QLabel("0")
            value.setObjectName("metricValue")
            card_layout.addWidget(small)
            card_layout.addWidget(value)
            cards.addWidget(card)
            self.cards.append(value)
        self.layout.addLayout(cards)
        section = QLabel("Lịch học hôm nay")
        section.setObjectName("sectionTitle")
        self.layout.addWidget(section)
        self.today_table = make_table(["Lớp học", "Môn", "Lịch", "Địa điểm", "Sĩ số"])
        self.layout.addWidget(self.today_table, 1)
        self.refresh()

    def refresh(self):
        today = date.today()
        weekday = today.weekday()
        day_code = f"T{weekday + 2}" if weekday < 5 else ("T7" if weekday == 5 else "CN")
        info = self.storage.overview(today.strftime("%Y-%m"), day_code)
        self.cards[0].setText(str(info["student_count"]))
        self.cards[1].setText(str(info["class_count"]))
        self.cards[2].setText(money(info["collected"]))
        self.cards[3].setText(money(info["outstanding"]))
        self.today_table.setRowCount(0)
        for record in info["classes_today"]:
            row = self.today_table.rowCount()
            self.today_table.insertRow(row)
            for col, value in enumerate((record["name"], record["subject"], record["schedule"], record["location"], record["student_count"])):
                put(self.today_table, row, col, value)
        if not info["classes_today"]:
            self.today_table.setRowCount(1)
            self.today_table.setSpan(0, 0, 1, 5)
            put(self.today_table, 0, 0, "Chưa có lịch học nào được xếp cho hôm nay.")


class StudentsPage(Page):
    def __init__(self, storage):
        super().__init__("Học sinh", "Quản lý hồ sơ và thông tin liên hệ.")
        self.storage = storage
        toolbar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm theo tên, điện thoại hoặc phụ huynh…")
        self.search.textChanged.connect(self.refresh)
        self.active_filter = QComboBox()
        self.active_filter.addItem("Tất cả trạng thái", None)
        self.active_filter.addItem("Đang học", 1)
        self.active_filter.addItem("Đã nghỉ", 0)
        self.active_filter.currentIndexChanged.connect(self.refresh)
        self.add_button = QPushButton("＋  Thêm học sinh")
        self.add_button.setObjectName("primaryButton")
        self.add_button.clicked.connect(self.add_student)
        self.edit_button = QPushButton("Sửa")
        self.edit_button.clicked.connect(self.edit_student)
        self.toggle_button = QPushButton("Đổi trạng thái")
        self.toggle_button.clicked.connect(self.toggle_student)
        toolbar.addWidget(self.search, 1)
        toolbar.addWidget(self.active_filter)
        toolbar.addWidget(self.edit_button)
        toolbar.addWidget(self.toggle_button)
        toolbar.addWidget(self.add_button)
        self.layout.addLayout(toolbar)
        self.table = make_table(["Họ và tên", "Điện thoại", "Phụ huynh", "Môn học / ghi chú", "Trạng thái"])
        self.table.doubleClicked.connect(self.edit_student)
        self.layout.addWidget(self.table, 1)
        self.refresh()

    def selected(self):
        row = self.table.currentRow()
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole) if row >= 0 and self.table.item(row, 0) else None

    def refresh(self, *_):
        status = self.active_filter.currentData()
        records = self.storage.students(self.search.text(), active_only=(status == 1))
        if status == 0:
            records = [record for record in records if not record["active"]]
        self.table.setRowCount(len(records))
        for row, record in enumerate(records):
            put(self.table, row, 0, record["name"], record["id"])
            put(self.table, row, 1, record["phone"] or "—")
            put(self.table, row, 2, record["guardian"] or "—")
            put(self.table, row, 3, record["subject_note"] or "—")
            put(self.table, row, 4, "Đang học" if record["active"] else "Đã nghỉ")

    def add_student(self):
        dialog = StudentDialog(self)
        if dialog.exec() == StudentDialog.DialogCode.Accepted:
            try:
                self.storage.add_student(**dialog.values())
                self.refresh()
            except ValueError as error:
                QMessageBox.warning(self, "Không thể lưu", str(error))

    def edit_student(self, *_):
        student_id = self.selected()
        if student_id is None:
            return
        student = next((r for r in self.storage.students() if r["id"] == student_id), None)
        if not student:
            return
        dialog = StudentDialog(self, student)
        if dialog.exec() == StudentDialog.DialogCode.Accepted:
            try:
                self.storage.update_student(student_id, **dialog.values())
                self.refresh()
            except ValueError as error:
                QMessageBox.warning(self, "Không thể lưu", str(error))

    def toggle_student(self):
        student_id = self.selected()
        if student_id is not None:
            student = next(r for r in self.storage.students() if r["id"] == student_id)
            self.storage.update_student(student_id, active=0 if student["active"] else 1)
            self.refresh()


class ClassesPage(Page):
    def __init__(self, storage):
        super().__init__("Lớp học", "Tạo lớp, sắp xếp lịch và quản lý danh sách học sinh.")
        self.storage = storage
        toolbar = QHBoxLayout()
        toolbar.addStretch(1)
        self.roster_button = QPushButton("Danh sách học sinh")
        self.roster_button.clicked.connect(self.manage_roster)
        self.edit_button = QPushButton("Sửa lớp")
        self.edit_button.clicked.connect(self.edit_class)
        self.toggle_button = QPushButton("Đổi trạng thái")
        self.toggle_button.clicked.connect(self.toggle_class)
        self.add_button = QPushButton("＋  Tạo lớp học")
        self.add_button.setObjectName("primaryButton")
        self.add_button.clicked.connect(self.add_class)
        toolbar.addWidget(self.roster_button)
        toolbar.addWidget(self.edit_button)
        toolbar.addWidget(self.toggle_button)
        toolbar.addWidget(self.add_button)
        self.layout.addLayout(toolbar)
        self.table = make_table(["Tên lớp", "Môn / khối", "Lịch học", "Địa điểm", "Học sinh", "Học phí / tháng", "Trạng thái"])
        self.table.doubleClicked.connect(self.edit_class)
        self.layout.addWidget(self.table, 1)
        self.refresh()

    def refresh(self):
        records = self.storage.classes()
        self.table.setRowCount(len(records))
        for row, record in enumerate(records):
            put(self.table, row, 0, record["name"], record["id"])
            put(self.table, row, 1, " · ".join(x for x in (record["subject"], record["grade"]) if x))
            put(self.table, row, 2, record["schedule"] or "—")
            put(self.table, row, 3, record["location"] or "—")
            put(self.table, row, 4, record["student_count"])
            put(self.table, row, 5, money(record["monthly_fee"]))
            put(self.table, row, 6, "Đang mở" if record["active"] else "Đã đóng")

    def selected(self):
        row = self.table.currentRow()
        return self.table.item(row, 0) if row >= 0 else None

    def add_class(self):
        dialog = ClassDialog(self)
        if dialog.exec() == ClassDialog.DialogCode.Accepted:
            try:
                self.storage.add_class(**dialog.values())
                self.refresh()
            except ValueError as error:
                QMessageBox.warning(self, "Không thể lưu", str(error))

    def edit_class(self, *_):
        item = self.selected()
        if not item:
            return
        class_id = item.data(Qt.ItemDataRole.UserRole)
        record = next((r for r in self.storage.classes() if r["id"] == class_id), None)
        if not record:
            return
        dialog = ClassDialog(self, record)
        if dialog.exec() == ClassDialog.DialogCode.Accepted:
            try:
                self.storage.update_class(class_id, **dialog.values())
                self.refresh()
            except ValueError as error:
                QMessageBox.warning(self, "Không thể lưu", str(error))

    def toggle_class(self):
        item = self.selected()
        if item:
            record = next(r for r in self.storage.classes() if r["id"] == item.data(Qt.ItemDataRole.UserRole))
            self.storage.update_class(record["id"], active=0 if record["active"] else 1)
            self.refresh()

    def manage_roster(self):
        item = self.selected()
        if item:
            RosterDialog(self.storage, item.data(Qt.ItemDataRole.UserRole), item.text(), self).exec()
            self.refresh()


class AttendancePage(Page):
    STATUS = [("Có mặt", "present"), ("Vắng", "absent"), ("Có phép", "excused")]

    def __init__(self, storage):
        super().__init__("Điểm danh", "Chọn lớp và ngày học để ghi nhận tình trạng từng học sinh.")
        self.storage = storage
        toolbar = QHBoxLayout()
        self.class_select = QComboBox()
        self.class_select.currentIndexChanged.connect(self.refresh_roster)
        self.day = QDateEdit()
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("dd/MM/yyyy")
        self.day.setDate(QDate.currentDate())
        self.day.dateChanged.connect(self.refresh_roster)
        toolbar.addWidget(QLabel("Lớp"))
        toolbar.addWidget(self.class_select, 1)
        toolbar.addWidget(QLabel("Ngày học"))
        toolbar.addWidget(self.day)
        self.layout.addLayout(toolbar)
        self.table = make_table(["Học sinh", "Điện thoại", "Trạng thái", "Ghi chú"])
        self.layout.addWidget(self.table, 1)
        self.save_button = QPushButton("Lưu điểm danh")
        self.save_button.setObjectName("primaryButton")
        self.save_button.clicked.connect(self.save)
        self.layout.addWidget(self.save_button, alignment=Qt.AlignmentFlag.AlignRight)
        self.refresh_classes()

    def refresh(self):
        self.refresh_classes()

    def refresh_classes(self):
        selected = self.class_select.currentData()
        self.class_select.blockSignals(True)
        self.class_select.clear()
        for record in self.storage.classes(active_only=True):
            self.class_select.addItem(record["name"], record["id"])
        if selected is not None:
            idx = self.class_select.findData(selected)
            if idx >= 0:
                self.class_select.setCurrentIndex(idx)
        self.class_select.blockSignals(False)
        self.refresh_roster()

    def refresh_roster(self, *_):
        class_id = self.class_select.currentData()
        self.table.setRowCount(0)
        self.save_button.setEnabled(class_id is not None)
        if class_id is None:
            return
        day = self.day.date().toString("yyyy-MM-dd")
        records = self.storage.attendance_roster(class_id, day)
        self.table.setRowCount(len(records))
        for row, record in enumerate(records):
            put(self.table, row, 0, record["name"], record["student_id"])
            put(self.table, row, 1, record["phone"] or "—")
            select = QComboBox()
            for title, value in self.STATUS:
                select.addItem(title, value)
            select.setCurrentIndex(max(0, select.findData(record["status"])))
            self.table.setCellWidget(row, 2, select)
            self.table.setItem(row, 3, QTableWidgetItem(record["note"]))

    def save(self):
        class_id = self.class_select.currentData()
        if class_id is None:
            return
        records = []
        for row in range(self.table.rowCount()):
            records.append({
                "student_id": self.table.item(row, 0).data(Qt.ItemDataRole.UserRole),
                "status": self.table.cellWidget(row, 2).currentData(),
                "note": self.table.item(row, 3).text(),
            })
        self.storage.save_attendance(class_id, self.day.date().toString("yyyy-MM-dd"), records)
        QMessageBox.information(self, "Đã lưu", "Điểm danh đã được lưu.")


class TuitionPage(Page):
    def __init__(self, storage):
        super().__init__("Học phí", "Theo dõi khoản cần thu và ghi nhận thanh toán theo tháng.")
        self.storage = storage
        toolbar = QHBoxLayout()
        self.month = QDateEdit()
        self.month.setCalendarPopup(True)
        self.month.setDisplayFormat("MM/yyyy")
        self.month.setDate(QDate.currentDate())
        self.month.dateChanged.connect(self.refresh)
        toolbar.addWidget(QLabel("Tháng"))
        toolbar.addWidget(self.month)
        toolbar.addStretch(1)
        self.collect_button = QPushButton("＋  Ghi nhận thanh toán")
        self.collect_button.setObjectName("primaryButton")
        self.collect_button.clicked.connect(self.collect)
        toolbar.addWidget(self.collect_button)
        self.layout.addLayout(toolbar)
        self.summary = QLabel()
        self.summary.setObjectName("muted")
        self.layout.addWidget(self.summary)
        self.table = make_table(["Học sinh", "Lớp", "Học phí", "Đã đóng", "Còn thiếu", "Trạng thái"])
        self.layout.addWidget(self.table, 1)
        self.refresh()

    def month_key(self):
        return self.month.date().toString("yyyy-MM")

    def refresh(self, *_):
        records = self.storage.tuition_rows(self.month_key())
        self.table.setRowCount(len(records))
        total_due = total_paid = total_remaining = 0
        for row, record in enumerate(records):
            total_due += record["amount"]
            total_paid += record["paid"]
            total_remaining += record["remaining"]
            put(self.table, row, 0, record["student_name"], record["id"])
            put(self.table, row, 1, record["class_name"])
            put(self.table, row, 2, money(record["amount"]))
            put(self.table, row, 3, money(record["paid"]))
            put(self.table, row, 4, money(record["remaining"]))
            state = "Đã thanh toán" if record["remaining"] == 0 else ("Chưa thanh toán" if record["paid"] == 0 else "Còn thiếu")
            put(self.table, row, 5, state)
        self.summary.setText(f"Tổng phải thu  {money(total_due)}     ·     Đã thu  {money(total_paid)}     ·     Còn thiếu  {money(total_remaining)}")
        self.collect_button.setEnabled(any(record["remaining"] > 0 for record in records))

    def collect(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Chọn học sinh", "Hãy chọn khoản học phí cần ghi nhận.")
            return
        charge_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        record = next((item for item in self.storage.tuition_rows(self.month_key()) if item["id"] == charge_id), None)
        if not record or record["remaining"] <= 0:
            return
        dialog = PaymentDialog(record["remaining"], self)
        if dialog.exec() == PaymentDialog.DialogCode.Accepted:
            try:
                self.storage.record_payment(charge_id, dialog.amount.value(), dialog.note.text())
                self.refresh()
            except ValueError as error:
                QMessageBox.warning(self, "Không thể lưu", str(error))


class MainWindow(QMainWindow):
    NAV_ITEMS = [("Tổng quan", "◫"), ("Học sinh", "♙"), ("Lớp học", "▤"), ("Điểm danh", "✓"), ("Học phí", "₫")]

    def __init__(self, storage):
        super().__init__()
        self.storage = storage
        self.setWindowTitle("Lớp học nhỏ")
        self.resize(1180, 760)
        self.setMinimumSize(920, 620)
        root = QWidget()
        self.setCentralWidget(root)
        data_menu = self.menuBar().addMenu("Dữ liệu")
        backup_action = data_menu.addAction("Sao lưu dữ liệu…")
        backup_action.triggered.connect(self.backup_database)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(225)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 24, 18, 18)
        brand = QLabel("Lớp học nhỏ")
        brand.setObjectName("brand")
        side.addWidget(brand)
        side.addSpacing(28)
        self.nav_buttons = []
        for index, (name, icon) in enumerate(self.NAV_ITEMS):
            button = QPushButton(f"{icon}    {name}")
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, page=index: self.show_page(page))
            side.addWidget(button)
            self.nav_buttons.append(button)
        side.addStretch(1)
        foot = QLabel()
        foot.setObjectName("sidebarFoot")
        self.stack = QStackedWidget()
        self.pages = [
            DashboardPage(storage), StudentsPage(storage), ClassesPage(storage),
            AttendancePage(storage), TuitionPage(storage),
        ]
        for page in self.pages:
            self.stack.addWidget(page)
        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.show_page(0)

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        for button_index, button in enumerate(self.nav_buttons):
            button.setChecked(button_index == index)
        self.pages[index].refresh()

    def backup_database(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Sao lưu dữ liệu", "lop_hoc_nho_backup.sqlite3", "SQLite database (*.sqlite3 *.db)"
        )
        if not path:
            return
        try:
            self.storage.backup_to(path)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "Không thể sao lưu", str(error))
            return
        QMessageBox.information(self, "Đã sao lưu", f"Bản sao lưu đã được lưu tại:\n{path}")


APP_STYLE = """
QMainWindow, QWidget { background: #f6f8fb; color: #17212f; font-family: 'Segoe UI'; font-size: 10pt; }
#sidebar { background: pink; }
#brand { color: black; font-size: 17pt; font-weight: 700; padding: 3px 4px; }
QPushButton#navButton { color: black; background: transparent; border: none; border-radius: 9px; text-align: left; padding: 12px; font-weight: 600; }
QPushButton#navButton:hover { background: black; color: white; }
QPushButton#navButton:checked { background: #d9f3eb; color: #154536; }
#pageTitle { color: #142536; font-size: 23pt; font-weight: 700; }
#sectionTitle { color: #1c2e3c; font-size: 14pt; font-weight: 650; padding-top: 9px; }
#muted { color: #71808c; }
#metricCard { background: white; border: 1px solid #e8edf1; border-radius: 12px; }
#metricValue { color: #163e4b; font-size: 21pt; font-weight: 700; }
QLineEdit, QComboBox, QDateEdit, QSpinBox, QTextEdit { background: white; border: 1px solid #dce4e9; border-radius: 7px; padding: 8px; min-height: 22px; }
QPushButton { background: white; border: 1px solid #dce4e9; border-radius: 7px; padding: 9px 13px; color: #243848; font-weight: 600; }
QPushButton:hover { background: #eef4f5; }
QPushButton#primaryButton { background: #147d68; color: white; border: 1px solid #147d68; padding: 10px 15px; }
QPushButton#primaryButton:hover { background: #106752; }
QPushButton#primaryButton:disabled { background: #9abdb5; border-color: #9abdb5; }
QTableWidget { background: white; border: 1px solid #e5ebef; border-radius: 9px; gridline-color: #edf1f4; alternate-background-color: #f8fafb; selection-background-color: #d9f3eb; selection-color: #163e4b; }
QHeaderView::section { background: #f0f4f6; color: #586a77; font-weight: 650; border: none; border-bottom: 1px solid #e2e9ed; padding: 10px; }
QTableWidget::item { padding: 7px; }
"""
