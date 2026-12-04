from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from ...dialogs import StudentDialog
from ..common import AttendancePieWidget, Page, guarded, make_table, put, put_badge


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
        self.active_filter.addItem("Đang học", True)
        self.active_filter.addItem("Đã nghỉ", False)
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
        self.root.addWidget(toolbar_card)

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
        self.root.addLayout(body, 1)
        self.refresh()

    def toggle_drawer(self):
        visible = not self.drawer.isVisible()
        self.drawer.setVisible(visible)
        self.toggle_drawer_btn.setText("Ẩn chi tiết" if visible else "Hiện chi tiết")

    def selected(self) -> int | None:
        row = self.table.currentRow()
        if row < 0 or not self.table.item(row, 0):
            return None
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)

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
        active_state = self.active_filter.currentData()
        records = self.storage.students(self.search.text(), active=active_state)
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