from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
)


class StudentDialog(QDialog):
    def __init__(self, parent=None, student=None):
        super().__init__(parent)
        self.setWindowTitle("Cập nhật học sinh" if student else "Thêm học sinh")
        self.setMinimumWidth(420)
        form = QFormLayout(self)
        self.name = QLineEdit(student["name"] if student else "")
        self.phone = QLineEdit(student["phone"] if student else "")
        self.guardian = QLineEdit(student["guardian"] if student else "")
        self.subject = QLineEdit(student["subject_note"] if student else "")
        self.notes = QTextEdit(student["notes"] if student else "")
        self.notes.setFixedHeight(76)
        form.addRow("Họ và tên *", self.name)
        form.addRow("Số điện thoại", self.phone)
        form.addRow("Phụ huynh", self.guardian)
        form.addRow("Môn học / ghi chú", self.subject)
        form.addRow("Ghi chú", self.notes)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self):
        return {
            "name": self.name.text().strip(),
            "phone": self.phone.text().strip(),
            "guardian": self.guardian.text().strip(),
            "subject_note": self.subject.text().strip(),
            "notes": self.notes.toPlainText().strip(),
        }

    def accept(self):
        if not self.name.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập tên học sinh.")
            return
        super().accept()


class ClassDialog(QDialog):
    def __init__(self, parent=None, class_record=None):
        super().__init__(parent)
        self.setWindowTitle("Cập nhật lớp học" if class_record else "Tạo lớp học")
        self.setMinimumWidth(440)
        form = QFormLayout(self)
        self.name = QLineEdit()
        self.subject = QLineEdit()
        self.grade = QLineEdit()
        self.teacher = QLineEdit()
        self.location = QLineEdit()
        self.schedule = QLineEdit()
        self.schedule.setPlaceholderText("Ví dụ: T2, T4 · 18:00")
        self.fee = QSpinBox()
        self.fee.setRange(0, 1_000_000_000)
        self.fee.setSingleStep(50_000)
        self.fee.setSuffix(" đ / tháng")
        if class_record:
            self.name.setText(class_record["name"])
            self.subject.setText(class_record["subject"])
            self.grade.setText(class_record["grade"])
            self.teacher.setText(class_record["teacher"])
            self.location.setText(class_record["location"])
            self.schedule.setText(class_record["schedule"])
            self.fee.setValue(class_record["monthly_fee"])
        for label, widget in (
            ("Tên lớp *", self.name), ("Môn học *", self.subject), ("Khối", self.grade),
            ("Giáo viên", self.teacher), ("Địa điểm", self.location), ("Lịch học", self.schedule),
            ("Học phí", self.fee),
        ):
            form.addRow(label, widget)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self):
        return {
            "name": self.name.text().strip(), "subject": self.subject.text().strip(),
            "grade": self.grade.text().strip(), "teacher": self.teacher.text().strip(),
            "location": self.location.text().strip(), "schedule": self.schedule.text().strip(),
            "monthly_fee": self.fee.value(),
        }

    def accept(self):
        if not self.name.text().strip() or not self.subject.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập tên lớp và môn học.")
            return
        super().accept()


class RosterDialog(QDialog):
    def __init__(self, storage, class_id, class_name, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.class_id = class_id
        self.setWindowTitle(f"Danh sách · {class_name}")
        self.setMinimumSize(460, 430)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Học sinh trong lớp"))
        self.enrolled = QListWidget()
        layout.addWidget(self.enrolled)
        row = QHBoxLayout()
        self.available = QComboBox()
        self.add_button = QPushButton("Thêm vào lớp")
        self.remove_button = QPushButton("Bỏ khỏi lớp")
        row.addWidget(self.available, 1)
        row.addWidget(self.add_button)
        row.addWidget(self.remove_button)
        layout.addLayout(row)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        close.accepted.connect(self.accept)
        layout.addWidget(close)
        self.add_button.clicked.connect(self.add_student)
        self.remove_button.clicked.connect(self.remove_student)
        self.refresh()

    def refresh(self):
        self.enrolled.clear()
        for student in self.storage.enrollment_students(self.class_id):
            item = f"{student['name']}  ·  {student['phone'] or 'Chưa có số điện thoại'}"
            self.enrolled.addItem(item)
            self.enrolled.item(self.enrolled.count() - 1).setData(256, student["id"])
        self.available.clear()
        for student in self.storage.available_students(self.class_id):
            self.available.addItem(student["name"], student["id"])
        self.add_button.setEnabled(self.available.count() > 0)

    def add_student(self):
        student_id = self.available.currentData()
        if student_id is not None:
            self.storage.enroll_student(student_id, self.class_id)
            self.refresh()

    def remove_student(self):
        item = self.enrolled.currentItem()
        if item:
            self.storage.remove_enrollment(item.data(256), self.class_id)
            self.refresh()


class PaymentDialog(QDialog):
    def __init__(self, remaining: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ghi nhận học phí")
        form = QFormLayout(self)
        self.amount = QSpinBox()
        self.amount.setRange(1, max(remaining, 1))
        self.amount.setValue(remaining)
        self.amount.setSuffix(" đ")
        self.note = QLineEdit()
        self.note.setPlaceholderText("Ví dụ: Đóng tiền mặt")
        form.addRow("Số còn thiếu", QLabel(f"{remaining:,.0f} đ"))
        form.addRow("Số tiền thu", self.amount)
        form.addRow("Ghi chú", self.note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
