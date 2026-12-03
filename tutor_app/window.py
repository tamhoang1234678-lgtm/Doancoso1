import functools
import logging
import sqlite3
from datetime import date

from PySide6.QtCore import QDate, QEvent, QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .dialogs import ClassDialog, PaymentDialog, PaymentHistoryDialog, RosterDialog, StudentDialog
from .schedule import parse_schedule


def money(value):
    return f"{int(value or 0):,}".replace(",", ".") + " đ"


def guarded(method):
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except ValueError as error:
            QMessageBox.warning(self, "Không thể thực hiện", str(error))
        except (sqlite3.Error, OSError):
            logging.exception("Lỗi CSDL/tệp trong %s", method.__name__)
            QMessageBox.critical(
                self,
                "Lỗi cơ sở dữ liệu",
                "Không thể ghi dữ liệu. Chi tiết đã được lưu vào nhật ký.",
            )

    return wrapper


def make_table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(52)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.horizontalHeader().setHighlightSections(False)
    table.setShowGrid(False)
    table.setAlternatingRowColors(False)
    return table


def put(table, row, col, value, data=None):
    item = QTableWidgetItem(str(value))
    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    if data is not None:
        item.setData(Qt.ItemDataRole.UserRole, data)
    table.setItem(row, col, item)
    return item


def put_badge(table, row, col, text, kind="green"):
    colors = {
        "green": ("#dcfce7", "#15803d"),
        "red": ("#fee2e2", "#b91c1c"),
        "amber": ("#fef3c7", "#b45309"),
        "blue": ("#e0f2fe", "#0369a1"),
        "gray": ("#f1f5f9", "#475569"),
    }
    bg, fg = colors.get(kind, colors["gray"])
    container = QWidget()
    container.setStyleSheet("background: transparent;")
    layout = QHBoxLayout(container)
    layout.setContentsMargins(8, 6, 8, 6)
    layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
    badge = QLabel(text)
    badge.setStyleSheet(
        f"background: {bg}; color: {fg}; border-radius: 11px; "
        "padding: 4px 12px; font-weight: 700; font-size: 12px;"
    )
    layout.addWidget(badge)
    table.setCellWidget(row, col, container)


def make_metric_row(items):
    layout = QHBoxLayout()
    layout.setSpacing(16)
    labels = []
    for title, accent in items:
        card = QFrame()
        card.setObjectName("metricCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 16, 20, 16)
        card_layout.setSpacing(6)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        small = QLabel(title)
        small.setObjectName("cardLabel")
        small.setAlignment(Qt.AlignmentFlag.AlignCenter)

        value = QLabel("0")
        value.setObjectName("metricValue")
        value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value.setStyleSheet(f"color: {accent}; font-size: 24px; font-weight: 800;")

        card_layout.addWidget(small)
        card_layout.addWidget(value)
        layout.addWidget(card)
        labels.append(value)
    return layout, labels


class AttendancePieWidget(QWidget):
    ITEMS = [
        ("present", "Đi học", "#22c55e"),
        ("late", "Đi trễ", "#f59e0b"),
        ("excused", "Vắng phép", "#3b82f6"),
        ("absent", "Vắng", "#ef4444"),
    ]

    def __init__(self):
        super().__init__()
        self.counts = {"present": 0, "late": 0, "excused": 0, "absent": 0}
        self.setMinimumHeight(140)
        self.setStyleSheet("background: transparent;")

    def set_counts(self, counts: dict):
        self.counts = {key: int(counts.get(key, 0)) for key, _, _ in self.ITEMS}
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        total = sum(self.counts.values())
        pie_size = 106
        pie_rect = QRectF(4, (self.height() - pie_size) / 2, pie_size, pie_size)

        painter.setPen(Qt.PenStyle.NoPen)
        if total == 0:
            painter.setBrush(QColor("#e2e8f0"))
            painter.drawEllipse(pie_rect)
        else:
            start_angle = 90 * 16
            for key, _, hex_color in self.ITEMS:
                val = self.counts[key]
                if val <= 0:
                    continue
                span_angle = round((val / total) * 360 * 16)
                painter.setBrush(QColor(hex_color))
                painter.drawPie(pie_rect, start_angle, -span_angle)
                start_angle -= span_angle

        legend_x = int(pie_rect.right()) + 16
        y = int((self.height() - len(self.ITEMS) * 25) / 2) + 15
        font = painter.font()
        font.setPointSize(11)
        painter.setFont(font)

        for key, label, hex_color in self.ITEMS:
            val = self.counts[key]
            pct = round((val / total) * 100) if total > 0 else 0
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(hex_color))
            painter.drawEllipse(legend_x, y - 9, 9, 9)

            painter.setPen(QColor("#334155"))
            painter.drawText(legend_x + 15, y, f"{label}: {val} ({pct}%)")
            y += 25


class Page(QWidget):
    def __init__(self, title, subtitle=""):
        super().__init__()
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(24, 22, 24, 22)
        self.layout.setSpacing(18)

        header = QVBoxLayout()
        header.setSpacing(4)
        self.title = QLabel(title)
        self.title.setObjectName("pageTitle")
        header.addWidget(self.title)
        if subtitle:
            label = QLabel(subtitle)
            label.setObjectName("subtitle")
            header.addWidget(label)
        self.layout.addLayout(header)


class DashboardPage(Page):
    def __init__(self, storage):
        super().__init__("Tổng quan", "Theo dõi nhanh sĩ số, lớp học và tình hình thu học phí.")
        self.storage = storage
        cards_layout, self.cards = make_metric_row([
            ("Học sinh đang học", "#0f766e"),
            ("Lớp đang mở", "#0369a1"),
            ("Đã thu tháng này", "#15803d"),
            ("Còn cần thu", "#b45309"),
        ])
        self.layout.addLayout(cards_layout)

        panel = QFrame()
        panel.setObjectName("contentCard")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(20, 18, 20, 20)
        panel_layout.setSpacing(14)

        header_row = QHBoxLayout()
        header_row.setSpacing(12)

        section = QLabel("Lịch học hôm nay")
        section.setObjectName("sectionTitle")
        header_row.addWidget(section)
        header_row.addStretch(1)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Tìm theo lớp, môn, lịch hoặc địa điểm…")
        self.search_input.setFixedWidth(280)
        self.search_input.textChanged.connect(self.refresh)
        header_row.addWidget(self.search_input)

        self.sort_select = QComboBox()
        self.sort_select.setMinimumWidth(190)
        self.sort_select.addItem("Sắp xếp: Mặc định", "default")
        self.sort_select.addItem("Theo lớp học (A → Z)", "name")
        self.sort_select.addItem("Theo môn học (A → Z)", "subject")
        self.sort_select.addItem("Theo lịch học", "schedule")
        self.sort_select.addItem("Theo địa điểm", "location")
        self.sort_select.currentIndexChanged.connect(self.refresh)
        header_row.addWidget(self.sort_select)

        panel_layout.addLayout(header_row)

        self.today_table = make_table(["Lớp học", "Môn học", "Lịch học", "Địa điểm", "Sĩ số"])
        panel_layout.addWidget(self.today_table, 1)
        self.layout.addWidget(panel, 1)
        self.refresh()

    def refresh(self, *_):
        today = date.today()
        weekday = today.weekday()
        day_code = f"T{weekday + 2}" if weekday < 5 else ("T7" if weekday == 5 else "CN")
        info = self.storage.overview(today.strftime("%Y-%m"), day_code)
        self.cards[0].setText(str(info["student_count"]))
        self.cards[1].setText(str(info["class_count"]))
        self.cards[2].setText(money(info["collected"]))
        self.cards[3].setText(money(info["outstanding"]))

        classes = list(info["classes_today"])

        keyword = self.search_input.text().strip().lower()
        if keyword:
            classes = [
                r for r in classes
                if keyword in (r["name"] or "").lower()
                or keyword in (r["subject"] or "").lower()
                or keyword in (r["schedule"] or "").lower()
                or keyword in (r["location"] or "").lower()
            ]

        sort_key = self.sort_select.currentData()
        if sort_key and sort_key != "default":
            classes.sort(key=lambda r: (r.get(sort_key) or "").lower())

        self.today_table.setRowCount(0)
        for record in classes:
            row = self.today_table.rowCount()
            self.today_table.insertRow(row)
            put(self.today_table, row, 0, record["name"])
            put(self.today_table, row, 1, record["subject"])
            put(self.today_table, row, 2, record["schedule"])
            put(self.today_table, row, 3, record["location"] or "—")
            put_badge(self.today_table, row, 4, f"{record['student_count']} học sinh", "blue")

        if not classes:
            self.today_table.setRowCount(1)
            self.today_table.setSpan(0, 0, 1, 5)
            msg = "Không tìm thấy lớp học phù hợp có lịch trong hôm nay." if keyword else "Chưa có lịch học nào được xếp cho hôm nay."
            item = put(self.today_table, 0, 0, msg)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)


class StudentsPage(Page):
    def __init__(self, storage):
        super().__init__("Học sinh", "Quản lý hồ sơ học viên và thông tin liên hệ phụ huynh.")
        self.storage = storage

        toolbar_card = QFrame()
        toolbar_card.setObjectName("toolbarCard")
        toolbar = QHBoxLayout(toolbar_card)
        toolbar.setContentsMargins(16, 12, 16, 12)
        toolbar.setSpacing(12)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Tìm theo tên học sinh, số điện thoại hoặc phụ huynh…")
        self.search.textChanged.connect(self.refresh)

        self.active_filter = QComboBox()
        self.active_filter.setMinimumWidth(160)
        self.active_filter.addItem("Tất cả trạng thái", None)
        self.active_filter.addItem("Đang học", 1)
        self.active_filter.addItem("Đã nghỉ", 0)
        self.active_filter.currentIndexChanged.connect(self.refresh)

        self.toggle_drawer_btn = QPushButton("Ẩn chi tiết")
        self.toggle_drawer_btn.clicked.connect(self.toggle_drawer)

        self.add_button = QPushButton("＋  Thêm học sinh")
        self.add_button.setObjectName("primaryButton")
        self.add_button.clicked.connect(self.add_student)

        toolbar.addWidget(self.search, 1)
        toolbar.addWidget(self.active_filter)
        toolbar.addWidget(self.toggle_drawer_btn)
        toolbar.addWidget(self.add_button)
        self.layout.addWidget(toolbar_card)

        body = QHBoxLayout()
        body.setSpacing(18)

        table_card = QFrame()
        table_card.setObjectName("contentCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        self.table = make_table(["Họ và tên", "Điện thoại", "Phụ huynh", "Lớp đang học", "Trạng thái"])
        self.table.doubleClicked.connect(self.edit_student)
        self.table.activated.connect(self.edit_student)
        self.table.itemSelectionChanged.connect(self.update_drawer)
        table_layout.addWidget(self.table)
        body.addWidget(table_card, 7)

        self.drawer = QFrame()
        self.drawer.setObjectName("detailCard")
        self.drawer.setFixedWidth(290)
        drawer_layout = QVBoxLayout(self.drawer)
        drawer_layout.setContentsMargins(20, 18, 20, 18)
        drawer_layout.setSpacing(10)

        drawer_header = QLabel("Thông tin học viên")
        drawer_header.setObjectName("sectionTitle")
        drawer_header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        drawer_layout.addWidget(drawer_header)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("background: #e2e8f0; max-height: 1px;")
        drawer_layout.addWidget(line)

        self.d_name = QLabel("Chưa chọn học sinh")
        self.d_name.setStyleSheet("font-size: 17px; font-weight: 700; color: #0f172a; padding-top: 2px;")
        self.d_name.setWordWrap(True)
        drawer_layout.addWidget(self.d_name)

        self.d_phone = QLabel("Chọn một học sinh ở bảng bên trái để xem thông tin chi tiết.")
        self.d_phone.setObjectName("subtitle")
        self.d_phone.setWordWrap(True)

        self.d_guardian = QLabel("")
        self.d_guardian.setStyleSheet("font-size: 13.5px; color: #334155;")
        self.d_guardian.setWordWrap(True)

        self.d_subject = QLabel("")
        self.d_subject.setStyleSheet("font-size: 13.5px; color: #334155;")
        self.d_subject.setWordWrap(True)

        self.d_note = QLabel("")
        self.d_note.setStyleSheet("font-size: 13.5px; color: #475569;")
        self.d_note.setWordWrap(True)

        drawer_layout.addWidget(self.d_phone)
        drawer_layout.addWidget(self.d_guardian)
        drawer_layout.addWidget(self.d_subject)
        drawer_layout.addWidget(self.d_note)

        line2 = QFrame()
        line2.setFrameShape(QFrame.Shape.HLine)
        line2.setStyleSheet("background: #e2e8f0; max-height: 1px;")
        drawer_layout.addWidget(line2)

        chart_title = QLabel("Báo cáo điểm danh")
        chart_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #0f172a; padding-top: 2px;")
        drawer_layout.addWidget(chart_title)

        self.pie_chart = AttendancePieWidget()
        drawer_layout.addWidget(self.pie_chart)

        drawer_layout.addStretch(1)

        self.edit_button = QPushButton("Chỉnh sửa hồ sơ")
        self.edit_button.clicked.connect(self.edit_student)
        self.toggle_button = QPushButton("Cho nghỉ học")
        self.toggle_button.clicked.connect(self.toggle_student)
        drawer_layout.addWidget(self.edit_button)
        drawer_layout.addWidget(self.toggle_button)

        body.addWidget(self.drawer, 3)
        self.layout.addLayout(body, 1)
        self.refresh()

    def toggle_drawer(self):
        visible = not self.drawer.isVisible()
        self.drawer.setVisible(visible)
        self.toggle_drawer_btn.setText("Ẩn chi tiết" if visible else "Hiện chi tiết")

    def selected(self):
        row = self.table.currentRow()
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole) if row >= 0 and self.table.item(row, 0) else None

    def update_drawer(self):
        student_id = self.selected()
        student = self.storage.get_student(student_id) if student_id is not None else None
        if not student:
            self.d_name.setText("Chưa chọn học sinh")
            self.d_phone.setStyleSheet("font-size: 13.5px; color: #64748b;")
            self.d_phone.setText("Chọn một học sinh ở bảng bên trái để xem thông tin chi tiết.")
            self.d_guardian.setText("")
            self.d_subject.setText("")
            self.d_note.setText("")
            self.pie_chart.set_counts({})
            self.edit_button.setEnabled(False)
            self.toggle_button.setText("Cho nghỉ học")
            self.toggle_button.setEnabled(False)
            return
        self.d_name.setText(student["name"])
        self.d_phone.setStyleSheet("font-size: 13.5px; color: #334155;")
        self.d_phone.setText(f"• Điện thoại: {student['phone'] or 'Chưa cập nhật'}")
        self.d_guardian.setText(f"• Phụ huynh: {student['guardian'] or 'Chưa cập nhật'}")
        self.d_subject.setText(f"• Lớp học: {student['enrolled_classes'] or 'Chưa xếp lớp'}")
        self.d_note.setText(f"• Ghi chú: {student['notes'] or 'Không có'}")
        self.pie_chart.set_counts(self.storage.student_attendance_summary(student_id))
        self.edit_button.setEnabled(True)
        self.toggle_button.setText("Cho nghỉ học" if student["active"] else "Cho học lại")
        self.toggle_button.setEnabled(True)

    def refresh(self, *_):
        current_id = self.selected()
        status = self.active_filter.currentData()
        records = self.storage.students(self.search.text(), active_only=(status == 1))
        if status == 0:
            records = [record for record in records if not record["active"]]
        self.table.setRowCount(len(records))
        restore_row = -1
        for row, record in enumerate(records):
            put(self.table, row, 0, record["name"], record["id"])
            put(self.table, row, 1, record["phone"] or "—")
            put(self.table, row, 2, record["guardian"] or "—")
            put(self.table, row, 3, record["enrolled_classes"] or "—")
            if record["active"]:
                put_badge(self.table, row, 4, "Đang học", "green")
            else:
                put_badge(self.table, row, 4, "Đã nghỉ", "red")
            if current_id is not None and record["id"] == current_id:
                restore_row = row
        if restore_row >= 0:
            self.table.selectRow(restore_row)
        self.update_drawer()

    @guarded
    def add_student(self):
        dialog = StudentDialog(self, storage=self.storage)
        if dialog.exec() == StudentDialog.DialogCode.Accepted:
            self.storage.add_student(**dialog.values(), class_ids=dialog.selected_class_ids())
            self.refresh()

    @guarded
    def edit_student(self, *_):
        student_id = self.selected()
        if student_id is None:
            return
        student = self.storage.get_student(student_id)
        if not student:
            return
        dialog = StudentDialog(self, student, storage=self.storage)
        if dialog.exec() == StudentDialog.DialogCode.Accepted:
            self.storage.update_student(
                student_id,
                **dialog.values(),
                class_ids=dialog.selected_class_ids(),
            )
            self.refresh()

    @guarded
    def toggle_student(self):
        student_id = self.selected()
        if student_id is None:
            return
        student = self.storage.get_student(student_id)
        if not student:
            return
        if student["active"]:
            title = "Cho học sinh nghỉ học?"
            msg = (
                f"Xác nhận chuyển '{student['name']}' sang trạng thái Đã nghỉ?\n"
                "Học sinh sẽ không hiện trong bảng điểm danh và không phát sinh công nợ mới; "
                "lịch sử điểm danh và công nợ cũ vẫn được giữ nguyên."
            )
            new_active = 0
        else:
            title = "Cho học sinh học lại?"
            msg = f"Xác nhận cho '{student['name']}' học lại?"
            new_active = 1
        if QMessageBox.question(self, title, msg) != QMessageBox.StandardButton.Yes:
            return
        self.storage.update_student(student_id, active=new_active)
        self.refresh()


class ClassesPage(Page):
    def __init__(self, storage):
        super().__init__("Lớp học", "Tạo lớp mới, sắp xếp lịch học và xếp học sinh vào lớp.")
        self.storage = storage

        toolbar_card = QFrame()
        toolbar_card.setObjectName("toolbarCard")
        toolbar = QHBoxLayout(toolbar_card)
        toolbar.setContentsMargins(16, 12, 16, 12)
        toolbar.setSpacing(12)

        self.roster_button = QPushButton("Xếp học sinh vào lớp")
        self.roster_button.clicked.connect(self.manage_roster)
        self.edit_button = QPushButton("Sửa thông tin lớp")
        self.edit_button.clicked.connect(self.edit_class)
        self.toggle_button = QPushButton("Đóng lớp")
        self.toggle_button.clicked.connect(self.toggle_class)
        self.add_button = QPushButton("＋  Tạo lớp học")
        self.add_button.setObjectName("primaryButton")
        self.add_button.clicked.connect(self.add_class)

        toolbar.addWidget(self.roster_button)
        toolbar.addWidget(self.edit_button)
        toolbar.addWidget(self.toggle_button)
        toolbar.addStretch(1)
        toolbar.addWidget(self.add_button)
        self.layout.addWidget(toolbar_card)

        table_card = QFrame()
        table_card.setObjectName("contentCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        self.table = make_table(["Tên lớp", "Môn / khối", "Lịch học", "Địa điểm", "Sĩ số", "Học phí / tháng", "Trạng thái"])
        self.table.doubleClicked.connect(self.edit_class)
        self.table.activated.connect(self.edit_class)
        self.table.itemSelectionChanged.connect(self.update_actions)
        table_layout.addWidget(self.table)
        self.layout.addWidget(table_card, 1)
        self.refresh()

    def update_actions(self):
        item = self.selected()
        if not item:
            self.roster_button.setEnabled(False)
            self.edit_button.setEnabled(False)
            self.toggle_button.setText("Đóng lớp")
            self.toggle_button.setEnabled(False)
            return
        record = self.storage.get_class(item.data(Qt.ItemDataRole.UserRole))
        has_record = record is not None
        self.roster_button.setEnabled(has_record)
        self.edit_button.setEnabled(has_record)
        self.toggle_button.setEnabled(has_record)
        self.toggle_button.setText("Đóng lớp" if (record and record["active"]) else "Mở lại lớp")

    def refresh(self):
        current_item = self.selected()
        current_id = current_item.data(Qt.ItemDataRole.UserRole) if current_item else None
        records = self.storage.classes()
        self.table.setRowCount(len(records))
        restore_row = -1
        for row, record in enumerate(records):
            put(self.table, row, 0, record["name"], record["id"])
            put(self.table, row, 1, " · ".join(x for x in (record["subject"], record["grade"]) if x))
            put(self.table, row, 2, record["schedule"] or "—")
            put(self.table, row, 3, record["location"] or "—")
            put_badge(self.table, row, 4, f"{record['student_count']} học sinh", "blue")
            put(self.table, row, 5, money(record["monthly_fee"]))
            if record["active"]:
                put_badge(self.table, row, 6, "Đang mở", "green")
            else:
                put_badge(self.table, row, 6, "Đã đóng", "gray")
            if current_id is not None and record["id"] == current_id:
                restore_row = row
        if restore_row >= 0:
            self.table.selectRow(restore_row)
        self.update_actions()

    def selected(self):
        row = self.table.currentRow()
        return self.table.item(row, 0) if row >= 0 else None

    @guarded
    def add_class(self):
        dialog = ClassDialog(self, storage=self.storage)
        if dialog.exec() == ClassDialog.DialogCode.Accepted:
            self.storage.add_class(**dialog.values())
            self.refresh()

    @guarded
    def edit_class(self, *_):
        item = self.selected()
        if not item:
            return
        class_id = item.data(Qt.ItemDataRole.UserRole)
        record = self.storage.get_class(class_id)
        if not record:
            return
        dialog = ClassDialog(self, record, storage=self.storage)
        if dialog.exec() == ClassDialog.DialogCode.Accepted:
            self.storage.update_class(class_id, **dialog.values())
            self.refresh()

    @guarded
    def toggle_class(self):
        item = self.selected()
        if not item:
            return
        record = self.storage.get_class(item.data(Qt.ItemDataRole.UserRole))
        if not record:
            return
        if record["active"]:
            title = "Đóng lớp học?"
            msg = (
                f"Xác nhận đóng lớp '{record['name']}'?\n"
                "Lớp đóng sẽ không hiện ở Điểm danh và không phát sinh công nợ mới; công nợ cũ vẫn còn."
            )
            new_active = 0
        else:
            title = "Mở lại lớp học?"
            msg = (
                f"Xác nhận mở lại lớp '{record['name']}'?\n"
                "Lớp sẽ xuất hiện trở lại ở Điểm danh và hệ thống sẽ kiểm tra trùng phòng/giáo viên."
            )
            new_active = 1
        if QMessageBox.question(self, title, msg) != QMessageBox.StandardButton.Yes:
            return
        self.storage.update_class(record["id"], active=new_active)
        self.refresh()

    @guarded
    def manage_roster(self):
        item = self.selected()
        if item:
            RosterDialog(self.storage, item.data(Qt.ItemDataRole.UserRole), item.text(), self).exec()
            self.refresh()


class CenteredStatusCombo(QComboBox):
    def __init__(self):
        super().__init__()
        self.setEditable(True)
        edit = self.lineEdit()
        edit.setReadOnly(True)
        edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        edit.setCursor(Qt.CursorShape.PointingHandCursor)
        edit.setStyleSheet("background: transparent; border: none; padding: 0px; margin: 0px;")
        edit.installEventFilter(self)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def eventFilter(self, obj, event):
        if obj is self.lineEdit() and event.type() == QEvent.Type.MouseButtonRelease:
            self.showPopup()
            return True
        return super().eventFilter(obj, event)


class StatusSelectButton(QPushButton):
    OPTIONS = [
        ("Đi học", "present", "#dcfce7", "#15803d", "#86efac"),
        ("Đi trễ", "late", "#ffedd5", "#c2410c", "#fdba74"),
        ("Vắng", "absent", "#fee2e2", "#b91c1c", "#fca5a5"),
        ("Vắng phép", "excused", "#e0f2fe", "#0369a1", "#7dd3fc"),
    ]

    def __init__(self, current_value="present", on_change=None):
        super().__init__()
        self.on_change = on_change
        self._value = "present"
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(36)

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px; }"
            "QMenu::item { padding: 8px 18px; border-radius: 6px; color: #0f172a; font-size: 13.5px; font-weight: 600; }"
            "QMenu::item:selected { background: #f1f5f9; color: #0f766e; }"
        )
        menu.aboutToShow.connect(lambda: menu.setMinimumWidth(self.width()))
        for title, val, *_ in self.OPTIONS:
            action = menu.addAction(title)
            action.triggered.connect(lambda checked=False, v=val: self.set_value(v, notify=True))
        self.setMenu(menu)
        self.set_value(current_value, notify=False)

    def currentData(self):
        return self._value

    def set_value(self, value, notify=False):
        option = next((opt for opt in self.OPTIONS if opt[1] == value), self.OPTIONS[0])
        title, val, bg, fg, border = option
        self._value = val
        self.setText(title)
        self.setStyleSheet(
            f"QPushButton {{ background: {bg}; color: {fg}; border: 1px solid {border}; "
            "border-radius: 8px; padding: 4px 12px; font-weight: 700; font-size: 13px; }}"
            "QPushButton::menu-indicator { image: none; width: 0px; }"
        )
        if notify and self.on_change:
            self.on_change()


class AttendancePage(Page):
    def __init__(self, storage):
        super().__init__("Điểm danh", "Chọn lớp và buổi học để ghi nhận chuyên cần từng học sinh.")
        self.storage = storage
        self._dirty = False
        self._current_class_id = None
        self._current_day = QDate.currentDate()

        toolbar_card = QFrame()
        toolbar_card.setObjectName("toolbarCard")
        toolbar = QHBoxLayout(toolbar_card)
        toolbar.setContentsMargins(16, 12, 16, 12)
        toolbar.setSpacing(14)

        self.class_select = QComboBox()
        self.class_select.setMinimumWidth(240)
        self.class_select.currentIndexChanged.connect(self._on_class_changed)

        self.day = QDateEdit()
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("dd/MM/yyyy")
        self.day.setDate(self._current_day)
        self.day.setMaximumDate(QDate.currentDate())
        self.day.setMinimumWidth(145)
        self.day.dateChanged.connect(self._on_day_changed)

        self.mark_all_present_button = QPushButton("Đánh dấu tất cả có mặt")
        self.mark_all_present_button.clicked.connect(self.mark_all_present)

        lbl_class = QLabel("Lớp học:")
        lbl_class.setStyleSheet("font-weight: 700; color: #334155;")
        lbl_day = QLabel("Ngày học:")
        lbl_day.setStyleSheet("font-weight: 700; color: #334155;")

        toolbar.addWidget(lbl_class)
        toolbar.addWidget(self.class_select, 1)
        toolbar.addSpacing(8)
        toolbar.addWidget(lbl_day)
        toolbar.addWidget(self.day)
        toolbar.addWidget(self.mark_all_present_button)
        self.layout.addWidget(toolbar_card)

        self.schedule_warning = QLabel("")
        self.schedule_warning.setStyleSheet(
            "background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; "
            "border-radius: 8px; padding: 8px 14px; font-weight: 600;"
        )
        self.schedule_warning.setVisible(False)
        self.layout.addWidget(self.schedule_warning)

        cards_layout, self.cards = make_metric_row([
            ("Tổng sĩ số", "#0f172a"),
            ("Đi học", "#15803d"),
            ("Đi trễ", "#d97706"),
            ("Vắng", "#b91c1c"),
            ("Vắng phép", "#0369a1"),
        ])
        self.layout.addLayout(cards_layout)

        table_card = QFrame()
        table_card.setObjectName("contentCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        self.table = make_table(["Họ và tên học sinh", "Số điện thoại", "Trạng thái điểm danh", "Ghi chú buổi học"])
        self.table.verticalHeader().setDefaultSectionSize(56)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 155)
        self.table.setColumnWidth(2, 195)

        table_layout.addWidget(self.table)
        self.layout.addWidget(table_card, 1)

        self.save_button = QPushButton("✓  Lưu bảng điểm danh")
        self.save_button.setObjectName("primaryButton")
        self.save_button.clicked.connect(self.save)
        self.layout.addWidget(self.save_button, alignment=Qt.AlignmentFlag.AlignRight)
        self.refresh_classes()

    def _day_code(self, qdate: QDate) -> str:
        dow = qdate.dayOfWeek()
        return f"T{dow + 1}" if dow < 7 else "CN"

    def _update_schedule_warning(self):
        class_id = self.class_select.currentData()
        if class_id is None:
            self.schedule_warning.setVisible(False)
            return
        record = self.storage.get_class(class_id)
        if not record:
            self.schedule_warning.setVisible(False)
            return
        slot = parse_schedule(record.get("schedule") or "")
        code = self._day_code(self.day.date())
        if slot.days and code not in slot.days:
            self.schedule_warning.setText(
                f"Lưu ý: Ngày đã chọn ({code}) không nằm trong lịch học của lớp ({record['schedule']})."
            )
            self.schedule_warning.setVisible(True)
        else:
            self.schedule_warning.setVisible(False)

    def _confirm_discard_if_dirty(self) -> bool:
        if not self._dirty:
            return True
        reply = QMessageBox.question(
            self,
            "Chưa lưu điểm danh",
            "Bảng điểm danh hiện tại có thay đổi chưa lưu. Bạn có muốn chuyển đi và bỏ các thay đổi này không?",
        )
        return reply == QMessageBox.StandardButton.Yes

    def _on_class_changed(self, *_):
        new_id = self.class_select.currentData()
        if new_id == self._current_class_id:
            return
        if not self._confirm_discard_if_dirty():
            self.class_select.blockSignals(True)
            idx = self.class_select.findData(self._current_class_id)
            if idx >= 0:
                self.class_select.setCurrentIndex(idx)
            self.class_select.blockSignals(False)
            return
        self.refresh_roster()

    def _on_day_changed(self, new_date: QDate):
        if new_date == self._current_day:
            return
        if not self._confirm_discard_if_dirty():
            self.day.blockSignals(True)
            self.day.setDate(self._current_day)
            self.day.blockSignals(False)
            return
        self.refresh_roster()

    def _on_row_edited(self):
        self._dirty = True
        self.update_summary_cards()

    def mark_all_present(self):
        changed = False
        for row in range(self.table.rowCount()):
            container = self.table.cellWidget(row, 2)
            if container:
                btn = container.findChild(StatusSelectButton)
                if btn and btn.currentData() != "present":
                    btn.set_value("present", notify=False)
                    changed = True
        if changed:
            self._dirty = True
        self.update_summary_cards()

    def refresh(self):
        self.day.blockSignals(True)
        self.day.setMaximumDate(QDate.currentDate())
        self.day.blockSignals(False)
        self.refresh_classes()

    def update_summary_cards(self):
        total = self.table.rowCount()
        present = late = absent = excused = 0
        for row in range(total):
            container = self.table.cellWidget(row, 2)
            if container:
                btn = container.findChild(StatusSelectButton)
                if btn:
                    val = btn.currentData()
                    if val == "present":
                        present += 1
                    elif val == "late":
                        late += 1
                    elif val == "absent":
                        absent += 1
                    elif val == "excused":
                        excused += 1
        self.cards[0].setText(str(total))
        self.cards[1].setText(str(present))
        self.cards[2].setText(str(late))
        self.cards[3].setText(str(absent))
        self.cards[4].setText(str(excused))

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
        self._current_class_id = class_id
        self._current_day = self.day.date()
        self._dirty = False

        self.table.setRowCount(0)
        self.save_button.setEnabled(class_id is not None)
        self.mark_all_present_button.setEnabled(class_id is not None)
        self._update_schedule_warning()
        if class_id is None:
            self.update_summary_cards()
            return

        day = self.day.date().toString("yyyy-MM-dd")
        records = self.storage.attendance_roster(class_id, day)
        self.table.setRowCount(len(records))
        for row, record in enumerate(records):
            put(self.table, row, 0, record["name"], record["student_id"])
            put(self.table, row, 1, record["phone"] or "—")

            holder = QWidget()
            holder.setStyleSheet("background: transparent;")
            h_layout = QHBoxLayout(holder)
            h_layout.setContentsMargins(16, 9, 16, 9)
            select_btn = StatusSelectButton(record["status"], on_change=self._on_row_edited)
            h_layout.addWidget(select_btn)
            self.table.setCellWidget(row, 2, holder)

            note_holder = QWidget()
            note_holder.setStyleSheet("background: transparent;")
            n_layout = QHBoxLayout(note_holder)
            n_layout.setContentsMargins(14, 9, 14, 9)
            note_input = QLineEdit(record["note"] or "")
            note_input.setPlaceholderText("Nhập ghi chú…")
            note_input.setFixedHeight(36)
            note_input.setStyleSheet(
                "QLineEdit { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; "
                "padding: 4px 10px; font-size: 13.5px; color: #0f172a; }"
                "QLineEdit:focus { border: 1px solid #0f766e; background: #f8fafc; }"
            )
            note_input.textEdited.connect(lambda _text: setattr(self, "_dirty", True))
            n_layout.addWidget(note_input)
            self.table.setCellWidget(row, 3, note_holder)
        self.mark_all_present_button.setEnabled(len(records) > 0)
        self.update_summary_cards()

    @guarded
    def save(self):
        class_id = self.class_select.currentData()
        if class_id is None:
            return
        if self.schedule_warning.isVisible():
            reply = QMessageBox.question(
                self,
                "Điểm danh ngoài lịch học",
                f"{self.schedule_warning.text()}\nBạn vẫn muốn lưu buổi điểm danh (học bù) này chứ?",
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        records = []
        for row in range(self.table.rowCount()):
            btn = self.table.cellWidget(row, 2).findChild(StatusSelectButton)
            note_edit = self.table.cellWidget(row, 3).findChild(QLineEdit)
            records.append({
                "student_id": self.table.item(row, 0).data(Qt.ItemDataRole.UserRole),
                "status": btn.currentData(),
                "note": note_edit.text().strip() if note_edit else "",
            })
        self.storage.save_attendance(class_id, self.day.date().toString("yyyy-MM-dd"), records)
        self._dirty = False
        QMessageBox.information(self, "Đã lưu", "Bảng điểm danh đã được cập nhật thành công.")


class TuitionPage(Page):
    def __init__(self, storage):
        super().__init__("Học phí", "Quản lý công nợ học phí và ghi nhận thanh toán theo tháng.")
        self.storage = storage

        toolbar_card = QFrame()
        toolbar_card.setObjectName("toolbarCard")
        toolbar = QHBoxLayout(toolbar_card)
        toolbar.setContentsMargins(16, 12, 16, 12)
        toolbar.setSpacing(12)

        lbl_month = QLabel("Kỳ học phí tháng:")
        lbl_month.setStyleSheet("font-weight: 700; color: #334155;")
        self.month = QDateEdit()
        self.month.setCalendarPopup(True)
        self.month.setDisplayFormat("MM/yyyy")
        self.month.setDate(QDate.currentDate())
        self.month.setMinimumWidth(140)
        self.month.dateChanged.connect(self.refresh)

        self.history_button = QPushButton("Lịch sử thu")
        self.history_button.clicked.connect(self.show_history)

        self.generate_button = QPushButton("Lập công nợ tháng này")
        self.generate_button.clicked.connect(self.generate_charges)

        self.collect_button = QPushButton("＋  Ghi nhận thanh toán")
        self.collect_button.setObjectName("primaryButton")
        self.collect_button.clicked.connect(self.collect)

        toolbar.addWidget(lbl_month)
        toolbar.addWidget(self.month)
        toolbar.addStretch(1)
        toolbar.addWidget(self.history_button)
        toolbar.addWidget(self.generate_button)
        toolbar.addWidget(self.collect_button)
        self.layout.addWidget(toolbar_card)

        cards_layout, self.cards = make_metric_row([
            ("Tổng phải thu", "#0f172a"),
            ("Đã thu", "#15803d"),
            ("Còn thiếu", "#b91c1c"),
        ])
        self.layout.addLayout(cards_layout)

        table_card = QFrame()
        table_card.setObjectName("contentCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        self.table = make_table(["Học sinh", "Lớp học", "Mức học phí", "Đã đóng", "Còn thiếu", "Trạng thái"])
        self.table.doubleClicked.connect(self.show_history)
        self.table.activated.connect(self.show_history)
        table_layout.addWidget(self.table)
        self.layout.addWidget(table_card, 1)
        self.refresh()

    def month_key(self):
        return self.month.date().toString("yyyy-MM")

    def refresh(self, *_):
        mk = self.month_key()
        self.generate_button.setEnabled(mk <= date.today().strftime("%Y-%m"))

        records = self.storage.tuition_rows(mk)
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
            if record["remaining"] == 0:
                put_badge(self.table, row, 5, "Đã thanh toán", "green")
            elif record["paid"] == 0:
                put_badge(self.table, row, 5, "Chưa đóng", "red")
            else:
                put_badge(self.table, row, 5, "Còn thiếu", "amber")
        self.cards[0].setText(money(total_due))
        self.cards[1].setText(money(total_paid))
        self.cards[2].setText(money(total_remaining))
        self.history_button.setEnabled(bool(records))
        self.collect_button.setEnabled(any(record["remaining"] > 0 for record in records))

    @guarded
    def generate_charges(self):
        mk = self.month_key()
        created = self.storage.ensure_month_charges(mk)
        self.refresh()
        label = self.month.date().toString("MM/yyyy")
        if created > 0:
            QMessageBox.information(self, "Đã lập công nợ", f"Đã tạo {created} khoản học phí cho tháng {label}.")
        else:
            QMessageBox.information(self, "Đã cập nhật", f"Tất cả học sinh đang học trong tháng {label} đều đã có công nợ.")

    @guarded
    def collect(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Chọn học sinh", "Hãy chọn một dòng học phí cần ghi nhận thanh toán.")
            return
        charge_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        record = self.storage.get_charge(charge_id)
        if not record or record["remaining"] <= 0:
            return
        dialog = PaymentDialog(record["remaining"], self)
        if dialog.exec() == PaymentDialog.DialogCode.Accepted:
            self.storage.record_payment(
                charge_id,
                dialog.amount.value(),
                dialog.formatted_note(),
                paid_at=dialog.paid_at_iso(),
            )
            self.refresh()

    @guarded
    def show_history(self, *_):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Chọn học sinh", "Hãy chọn một dòng học phí để xem lịch sử thu.")
            return
        charge_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        record = self.storage.get_charge(charge_id)
        if not record:
            return
        dialog = PaymentHistoryDialog(self.storage, record, self)
        dialog.exec()
        if dialog.changed:
            self.refresh()


class MainWindow(QMainWindow):
    NAV_ITEMS = [("Tổng quan", "⊞"), ("Học sinh", "♟"), ("Lớp học", "▦"), ("Điểm danh", "✔"), ("Học phí", "₫")]

    def __init__(self, storage):
        super().__init__()
        self.storage = storage
        try:
            self.storage.ensure_month_charges(date.today().strftime("%Y-%m"))
        except (ValueError, sqlite3.Error):
            logging.exception("Không thể khởi tạo công nợ tháng hiện tại")
        self.setWindowTitle("Lớp học nhỏ · Quản lý lớp học & học phí")
        self.resize(1240, 790)
        self.setMinimumSize(980, 640)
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


APP_STYLE = """
QMainWindow, QWidget {
    background: #f4f6f9;
    color: #0f172a;
    font-family: 'SF Pro Text', 'Helvetica Neue', 'Segoe UI', Arial, sans-serif;
    font-size: 14px;
}
QLabel {
    background: transparent;
}
#sidebar {
    background: #ffffff;
    border-right: 1px solid #e2e8f0;
}
#brand {
    color: #0f766e;
    font-size: 24px;
    font-weight: 800;
    padding: 0 6px;
}
#brandSub {
    color: #475569;
    font-size: 13.5px;
    font-weight: 500;
    padding: 2px 6px 0 6px;
}
QPushButton#navButton {
    color: #475569;
    background: transparent;
    border: none;
    border-radius: 10px;
    text-align: left;
    padding: 13px 14px;
    font-size: 14.5px;
    font-weight: 400;
}
QPushButton#navButton:hover {
    background: #f1f5f9;
    color: #0f172a;
}
QPushButton#navButton:checked {
    background: #ccfbf1;
    color: #0f766e;
    font-weight: 500;
}
#pageTitle {
    color: #0f172a;
    font-size: 26px;
    font-weight: 800;
}
#subtitle {
    color: #64748b;
    font-size: 14px;
}
#sectionTitle {
    color: #0f172a;
    font-size: 16px;
    font-weight: 700;
}
#cardLabel {
    color: #64748b;
    font-size: 13px;
    font-weight: 600;
}
#metricCard, #toolbarCard, #contentCard, #detailCard {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
}
QLineEdit, QComboBox, QDateEdit, QTimeEdit, QSpinBox, QTextEdit {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 8px 12px;
    min-height: 22px;
    font-size: 14px;
    color: #0f172a;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QTimeEdit:focus, QSpinBox:focus, QTextEdit:focus {
    border: 1.5px solid #0f766e;
}
QComboBox::drop-down, QDateEdit::drop-down, QTimeEdit::drop-down {
    border: none;
    width: 24px;
}
QPushButton {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 9px 15px;
    color: #1e293b;
    font-size: 13.5px;
    font-weight: 600;
}
QPushButton:hover {
    background: #f8fafc;
    border-color: #94a3b8;
}
QPushButton#primaryButton {
    background: #0f766e;
    color: #ffffff;
    border: 1px solid #0f766e;
    padding: 10px 18px;
    font-weight: 700;
}
QPushButton#primaryButton:hover {
    background: #115e59;
}
QPushButton#primaryButton:disabled {
    background: #94a3b8;
    border-color: #94a3b8;
}
QTableWidget {
    background: #ffffff;
    border: none;
    border-radius: 12px;
    font-size: 14px;
    selection-background-color: #f0fdfa;
    selection-color: #0f172a;
}
QHeaderView::section {
    background: #f8fafc;
    color: #475569;
    font-size: 13px;
    font-weight: 700;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    padding: 12px 10px;
}
QTableWidget::item {
    padding: 8px 10px;
    border-bottom: 1px solid #f1f5f9;
}
QListWidget {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px;
    font-size: 14px;
}
QListWidget::item {
    padding: 8px 10px;
    border-radius: 6px;
}
QListWidget::item:selected {
    background: #ccfbf1;
    color: #0f766e;
}
"""