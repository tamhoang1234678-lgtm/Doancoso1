from PySide6.QtCore import QEvent, Qt, QTime
from PySide6.QtGui import QColor, QStandardItem, QStandardItemModel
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
    QSizePolicy,
    QSpinBox,
    QStyle,
    QStyleOptionComboBox,
    QStylePainter,
    QTextEdit,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)


def style_dialog_buttons(buttons):
    save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
    if save_btn:
        save_btn.setText("Lưu thông tin")
        save_btn.setObjectName("primaryButton")
    cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
    if cancel_btn:
        cancel_btn.setText("Hủy")
    close_btn = buttons.button(QDialogButtonBox.StandardButton.Close)
    if close_btn:
        close_btn.setText("Đóng")


def configure_form(form: QFormLayout):
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    form.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    form.setHorizontalSpacing(18)
    form.setVerticalSpacing(14)


def add_aligned_row(form: QFormLayout, text: str, widget):
    label = QLabel(text)
    label.setMinimumWidth(135)
    label.setStyleSheet("font-weight: 600; color: #334155; font-size: 14px;")
    if isinstance(widget, (QLineEdit, QSpinBox, QComboBox)):
        widget.setMinimumHeight(38)
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        label.setFixedHeight(38)
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    elif isinstance(widget, QLabel):
        widget.setMinimumHeight(34)
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        label.setFixedHeight(34)
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    else:
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    form.addRow(label, widget)


def parse_schedule(schedule_str: str):
    """Tách chuỗi 'T2, T4 · 18:00 - 19:30' thành tập thứ và cặp QTime (bắt đầu, kết thúc)."""
    if not schedule_str:
        return set(), None, None
    if "·" not in schedule_str:
        days = {d.strip().upper() for d in schedule_str.split(",") if d.strip()}
        return days, None, None
    days_part, time_part = [p.strip() for p in schedule_str.split("·", 1)]
    days = {d.strip().upper() for d in days_part.split(",") if d.strip()}
    if "-" not in time_part:
        return days, None, None
    t1_str, t2_str = [t.strip() for t in time_part.split("-", 1)]
    t1 = QTime.fromString(t1_str, "HH:mm")
    t2 = QTime.fromString(t2_str, "HH:mm")
    if not t1.isValid() or not t2.isValid():
        return days, None, None
    return days, t1, t2


class MultiClassComboBox(QComboBox):
    def __init__(self, classes_list, selected_ids=None, placeholder="Chọn lớp học (có thể chọn nhiều lớp)…"):
        super().__init__()
        self.placeholder = placeholder
        self.classes_by_id = {c["id"]: c for c in classes_list}
        self._model = QStandardItemModel(self)
        self.setModel(self._model)
        self.view().viewport().installEventFilter(self)

        selected_set = set(selected_ids or [])
        if not classes_list:
            empty_item = QStandardItem("Chưa có lớp học nào đang mở")
            empty_item.setFlags(Qt.ItemFlag.NoItemFlags)
            self._model.appendRow(empty_item)
        else:
            for c in classes_list:
                sched = c.get("schedule") or "Chưa xếp lịch"
                subj = c.get("subject") or ""
                label = f"{c['name']} ({subj}) · {sched}" if subj else f"{c['name']} · {sched}"
                item = QStandardItem(label)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                item.setData(c["id"], Qt.ItemDataRole.UserRole)
                item.setData(
                    Qt.CheckState.Checked if c["id"] in selected_set else Qt.CheckState.Unchecked,
                    Qt.ItemDataRole.CheckStateRole,
                )
                self._model.appendRow(item)

    def selected_classes(self):
        result = []
        for row in range(self._model.rowCount()):
            item = self._model.item(row)
            if item and item.checkState() == Qt.CheckState.Checked:
                cid = item.data(Qt.ItemDataRole.UserRole)
                if cid in self.classes_by_id:
                    result.append(self.classes_by_id[cid])
        return result

    def _find_conflict(self, candidate_id):
        cand = self.classes_by_id.get(candidate_id)
        if not cand:
            return None
        cand_days, cand_start, cand_end = parse_schedule(cand.get("schedule") or "")
        if not cand_days:
            return None

        for other in self.selected_classes():
            other_days, other_start, other_end = parse_schedule(other.get("schedule") or "")
            common_days = cand_days & other_days
            if not common_days:
                continue
            days_text = ", ".join(sorted(common_days))
            if cand_start and cand_end and other_start and other_end:
                if cand_start < other_end and other_start < cand_end:
                    t_cand = f"{cand_start.toString('HH:mm')} - {cand_end.toString('HH:mm')}"
                    t_other = f"{other_start.toString('HH:mm')} - {other_end.toString('HH:mm')}"
                    return (
                        f"Lớp '{cand['name']}' ({days_text} · {t_cand}) bị trùng lịch học "
                        f"với lớp '{other['name']}' ({days_text} · {t_other})."
                    )
            else:
                return f"Lớp '{cand['name']}' bị trùng ngày học ({days_text}) với lớp '{other['name']}'."
        return None

    def eventFilter(self, obj, event):
        if obj == self.view().viewport() and event.type() == QEvent.Type.MouseButtonRelease:
            index = self.view().indexAt(event.position().toPoint())
            if index.isValid():
                item = self._model.itemFromIndex(index)
                if item and (item.flags() & Qt.ItemFlag.ItemIsUserCheckable):
                    if item.checkState() == Qt.CheckState.Checked:
                        item.setCheckState(Qt.CheckState.Unchecked)
                    else:
                        cid = item.data(Qt.ItemDataRole.UserRole)
                        conflict = self._find_conflict(cid)
                        if conflict:
                            QMessageBox.warning(self, "Trùng lịch học", conflict)
                        else:
                            item.setCheckState(Qt.CheckState.Checked)
                    self.update()
                    return True
        return super().eventFilter(obj, event)

    def paintEvent(self, event):
        painter = QStylePainter(self)
        try:
            opt = QStyleOptionComboBox()
            self.initStyleOption(opt)
            selected = self.selected_classes()
            if selected:
                opt.currentText = ", ".join(c["name"] for c in selected)
            else:
                opt.currentText = self.placeholder
                opt.palette.setColor(opt.palette.ColorRole.ButtonText, QColor("#94a3b8"))
            painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, opt)
            painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, opt)
        finally:
            painter.end()
class StudentDialog(QDialog):
    def __init__(self, parent=None, student=None, storage=None):
        super().__init__(parent)
        self.storage = storage
        self.existing_subject_note = (student["subject_note"] or "") if student else ""
        self.setWindowTitle("Cập nhật hồ sơ học sinh" if student else "Thêm học sinh mới")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)

        header = QLabel("Cập nhật hồ sơ học sinh" if student else "Thêm học sinh mới")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet("font-size: 19px; font-weight: 800; color: #0f172a; padding-bottom: 4px;")
        layout.addWidget(header)

        form = QFormLayout()
        configure_form(form)

        self.name = QLineEdit(student["name"] if student else "")
        self.name.setPlaceholderText("Nhập họ và tên đầy đủ")
        self.phone = QLineEdit(student["phone"] if student else "")
        self.phone.setPlaceholderText("Ví dụ: 0905123456")
        self.guardian = QLineEdit(student["guardian"] if student else "")
        self.guardian.setPlaceholderText("Tên bố/mẹ hoặc người giám hộ")

        all_classes = self.storage.classes(active_only=False) if self.storage else []
        enrolled_ids = set(self.storage.student_class_ids(student["id"])) if (self.storage and student) else set()
        available_classes = [c for c in all_classes if c["active"] or c["id"] in enrolled_ids]
        placeholder = (
            f"Chọn lớp (đã ghi: {self.existing_subject_note})"
            if (self.existing_subject_note and not enrolled_ids)
            else "Chọn lớp học (có thể chọn nhiều lớp)…"
        )
        self.class_picker = MultiClassComboBox(available_classes, enrolled_ids, placeholder=placeholder)

        self.notes = QTextEdit(student["notes"] if student else "")
        self.notes.setFixedHeight(84)

        add_aligned_row(form, "Họ và tên *", self.name)
        add_aligned_row(form, "Số điện thoại", self.phone)
        add_aligned_row(form, "Phụ huynh", self.guardian)
        add_aligned_row(form, "Lớp / Môn đăng ký", self.class_picker)
        add_aligned_row(form, "Ghi chú thêm", self.notes)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        style_dialog_buttons(buttons)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_class_ids(self) -> list[int]:
        return [c["id"] for c in self.class_picker.selected_classes()]

    def values(self):
        selected = self.class_picker.selected_classes()
        if selected:
            parts = []
            for c in selected:
                subj = (c.get("subject") or "").strip()
                name = (c.get("name") or "").strip()
                if subj and subj.lower() not in name.lower():
                    parts.append(f"{name} ({subj})")
                else:
                    parts.append(name)
            subject_text = ", ".join(parts)
        else:
            subject_text = self.existing_subject_note if not self.storage else ""
        return {
            "name": self.name.text().strip(),
            "phone": self.phone.text().strip(),
            "guardian": self.guardian.text().strip(),
            "subject_note": subject_text,
            "notes": self.notes.toPlainText().strip(),
        }

    def accept(self):
        if not self.name.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập họ và tên học sinh.")
            return
        super().accept()
def parse_schedule(schedule_str: str):
    """Tách chuỗi 'T2, T4 · 18:00 - 19:30' thành tập thứ và cặp QTime (bắt đầu, kết thúc)."""
    if not schedule_str or "·" not in schedule_str:
        return set(), None, None
    days_part, time_part = [p.strip() for p in schedule_str.split("·", 1)]
    days = {d.strip().upper() for d in days_part.split(",") if d.strip()}
    if "-" not in time_part:
        return days, None, None
    t1_str, t2_str = [t.strip() for t in time_part.split("-", 1)]
    t1 = QTime.fromString(t1_str, "HH:mm")
    t2 = QTime.fromString(t2_str, "HH:mm")
    if not t1.isValid() or not t2.isValid():
        return days, None, None
    return days, t1, t2

class ClassDialog(QDialog):
    def __init__(self, parent=None, class_record=None, storage=None):
        super().__init__(parent)
        self.storage = storage
        self.class_record = class_record
        self.setWindowTitle("Cập nhật lớp học" if class_record else "Tạo lớp học mới")
        self.setMinimumWidth(580)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)

        header = QLabel("Cập nhật thông tin lớp" if class_record else "Tạo lớp học mới")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet("font-size: 19px; font-weight: 800; color: #0f172a; padding-bottom: 4px;")
        layout.addWidget(header)

        form = QFormLayout()
        configure_form(form)

        self.name = QLineEdit()
        self.name.setPlaceholderText("Ví dụ: Toán 12 - Nhóm A")
        self.subject = QLineEdit()
        self.subject.setPlaceholderText("Ví dụ: Toán")
        self.grade = QLineEdit()
        self.grade.setPlaceholderText("Ví dụ: Khối 12")
        self.teacher = QLineEdit()
        self.teacher.setPlaceholderText("Tên giáo viên phụ trách")
        self.location = QLineEdit()
        self.location.setPlaceholderText("Ví dụ: Phòng 201")

        schedule_box = QWidget()
        schedule_row = QHBoxLayout(schedule_box)
        schedule_row.setContentsMargins(0, 0, 0, 0)
        schedule_row.setSpacing(8)

        self.days_input = QLineEdit()
        self.days_input.setPlaceholderText("VD: T2, T4, T6")
        self.days_input.setMinimumHeight(38)

        self.start_time = QTimeEdit(QTime(18, 0))
        self.start_time.setDisplayFormat("HH:mm")
        self.start_time.setMinimumHeight(38)
        self.start_time.setFixedWidth(88)

        dash_lbl = QLabel("đến")
        dash_lbl.setStyleSheet("color: #64748b; font-weight: 600;")

        self.end_time = QTimeEdit(QTime(19, 30))
        self.end_time.setDisplayFormat("HH:mm")
        self.end_time.setMinimumHeight(38)
        self.end_time.setFixedWidth(88)

        schedule_row.addWidget(self.days_input, 1)
        schedule_row.addWidget(self.start_time)
        schedule_row.addWidget(dash_lbl)
        schedule_row.addWidget(self.end_time)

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
            self.fee.setValue(class_record["monthly_fee"])

            days_set, t1, t2 = parse_schedule(class_record["schedule"] or "")
            if days_set:
                raw_days = class_record["schedule"].split("·", 1)[0].strip()
                self.days_input.setText(raw_days)
            else:
                self.days_input.setText(class_record["schedule"] or "")
            if t1 and t2:
                self.start_time.setTime(t1)
                self.end_time.setTime(t2)

        for label, widget in (
            ("Tên lớp *", self.name),
            ("Môn học *", self.subject),
            ("Khối lớp", self.grade),
            ("Giáo viên", self.teacher),
            ("Phòng / Địa điểm", self.location),
            ("Lịch & Giờ học", schedule_box),
            ("Mức học phí", self.fee),
        ):
            add_aligned_row(form, label, widget)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        style_dialog_buttons(buttons)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        days = self.days_input.text().strip()
        t_start = self.start_time.time().toString("HH:mm")
        t_end = self.end_time.time().toString("HH:mm")
        schedule_str = f"{days} · {t_start} - {t_end}" if days else f"{t_start} - {t_end}"
        return {
            "name": self.name.text().strip(),
            "subject": self.subject.text().strip(),
            "grade": self.grade.text().strip(),
            "teacher": self.teacher.text().strip(),
            "location": self.location.text().strip(),
            "schedule": schedule_str,
            "monthly_fee": self.fee.value(),
        }

    def check_conflict(self):
        if not self.storage:
            return None
        new_days = {d.strip().upper() for d in self.days_input.text().split(",") if d.strip()}
        if not new_days:
            return None
        new_start = self.start_time.time()
        new_end = self.end_time.time()
        new_loc = self.location.text().strip().lower()
        new_teacher = self.teacher.text().strip().lower()
        current_id = self.class_record["id"] if self.class_record else None

        for existing in self.storage.classes(active_only=True):
            if current_id is not None and existing["id"] == current_id:
                continue
            ex_days, ex_start, ex_end = parse_schedule(existing["schedule"] or "")
            common_days = new_days & ex_days
            if not common_days or not ex_start or not ex_end:
                continue
            # Kiểm tra 2 khung giờ có giao nhau không
            if new_start < ex_end and ex_start < new_end:
                same_loc = new_loc and new_loc == (existing["location"] or "").strip().lower()
                same_teacher = new_teacher and new_teacher == (existing["teacher"] or "").strip().lower()
                days_text = ", ".join(sorted(common_days))
                time_text = f"{ex_start.toString('HH:mm')} - {ex_end.toString('HH:mm')}"
                if same_loc:
                    return f"Trùng phòng học '{existing['location']}' với lớp '{existing['name']}' vào {days_text} ({time_text})."
                if same_teacher:
                    return f"Trùng lịch dạy của giáo viên '{existing['teacher']}' với lớp '{existing['name']}' vào {days_text} ({time_text})."
        return None

    def accept(self):
        if not self.name.text().strip() or not self.subject.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập tên lớp và môn học.")
            return
        if self.end_time.time() <= self.start_time.time():
            QMessageBox.warning(self, "Giờ học chưa hợp lệ", "Giờ ra phải lớn hơn giờ bắt đầu.")
            return
        conflict_msg = self.check_conflict()
        if conflict_msg:
            QMessageBox.warning(self, "Trùng lịch học", conflict_msg)
            return
        super().accept()

class RosterDialog(QDialog):
    def __init__(self, storage, class_id, class_name, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.class_id = class_id
        self.setWindowTitle(f"Danh sách lớp · {class_name}")
        self.setMinimumSize(540, 480)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)

        header = QLabel(f"Học sinh đang học lớp {class_name}")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet("font-size: 19px; font-weight: 800; color: #0f172a; padding-bottom: 4px;")
        layout.addWidget(header)

        self.enrolled = QListWidget()
        layout.addWidget(self.enrolled, 1)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.available = QComboBox()
        self.available.setMinimumHeight(38)
        self.add_button = QPushButton("＋ Thêm vào lớp")
        self.add_button.setObjectName("primaryButton")
        self.remove_button = QPushButton("Xóa khỏi lớp")
        row.addWidget(self.available, 1)
        row.addWidget(self.add_button)
        row.addWidget(self.remove_button)
        layout.addLayout(row)

        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        style_dialog_buttons(close)
        close.rejected.connect(self.reject)
        close.accepted.connect(self.accept)
        layout.addWidget(close)

        self.add_button.clicked.connect(self.add_student)
        self.remove_button.clicked.connect(self.remove_student)
        self.refresh()

    def refresh(self):
        self.enrolled.clear()
        for student in self.storage.enrollment_students(self.class_id):
            item = f"{student['name']}   ·   {student['phone'] or 'Chưa có SĐT'}"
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
        self.setWindowTitle("Ghi nhận thanh toán học phí")
        self.setMinimumWidth(480)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(18)

        header = QLabel("Ghi nhận thanh toán")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet("font-size: 19px; font-weight: 800; color: #0f172a; padding-bottom: 4px;")
        layout.addWidget(header)

        form = QFormLayout()
        configure_form(form)

        self.amount = QSpinBox()
        self.amount.setRange(1, max(remaining, 1))
        self.amount.setValue(remaining)
        self.amount.setSingleStep(50_000)
        self.amount.setSuffix(" đ")

        self.note = QLineEdit()
        self.note.setPlaceholderText("Ví dụ: Chuyển khoản hoặc tiền mặt")

        rem_label = QLabel(f"{remaining:,.0f} đ")
        rem_label.setStyleSheet("font-weight: 700; color: #b91c1c; font-size: 16px;")

        add_aligned_row(form, "Số tiền còn thiếu", rem_label)
        add_aligned_row(form, "Số tiền thực thu", self.amount)
        add_aligned_row(form, "Hình thức / Ghi chú", self.note)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        style_dialog_buttons(buttons)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)