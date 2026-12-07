import logging
import sqlite3

from PySide6.QtCore import QDate, QEvent, QRegularExpression, QTime, Qt
from PySide6.QtGui import QColor, QGuiApplication, QRegularExpressionValidator, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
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
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from .schedule import DAY_CODES, format_schedule, overlaps, parse_schedule
from .ui.styles import is_compact_screen


def fit_dialog_to_screen(dialog: QDialog, preferred_width: int, preferred_height: int | None = None):
    screen = dialog.screen() or QGuiApplication.primaryScreen()
    if screen is None:
        return
    avail = screen.availableGeometry()
    max_w = max(360, int(avail.width() * 0.90))
    max_h = max(320, int(avail.height() * 0.86))
    dialog.setMaximumSize(max_w, max_h)

    hint = dialog.sizeHint()
    w = min(max(preferred_width, hint.width()), max_w)
    h = min(max(preferred_height or 0, hint.height()), max_h)
    dialog.resize(w, h)


def money(value) -> str:
    return f"{int(value or 0):,}".replace(",", ".") + " đ"


def _fmt_minutes(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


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
    compact = is_compact_screen()
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    form.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    form.setHorizontalSpacing(14 if compact else 18)
    form.setVerticalSpacing(9 if compact else 13)


def add_aligned_row(form: QFormLayout, text: str, widget):
    compact = is_compact_screen()
    field_h = 32 if compact else 38
    label_h = 30 if compact else 34
    label = QLabel(text)
    label.setMinimumWidth(122 if compact else 135)
    label.setStyleSheet(f"font-weight: 600; color: #334155; font-size: {'13px' if compact else '14px'};")
    if isinstance(widget, (QLineEdit, QSpinBox, QComboBox, QDateEdit)):
        widget.setMinimumHeight(field_h)
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        label.setFixedHeight(field_h)
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    elif isinstance(widget, QLabel):
        widget.setMinimumHeight(label_h)
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        label.setFixedHeight(label_h)
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    else:
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    form.addRow(label, widget)


class MultiClassComboBox(QComboBox):
    def __init__(self, classes_list, selected_ids=None, placeholder="Chọn lớp học (có thể chọn nhiều lớp)…"):
        super().__init__()
        self.placeholder = placeholder
        self.classes_by_id = {c["id"]: c for c in classes_list}
        self._model = QStandardItemModel(self)
        self.setModel(self._model)
        self.view().installEventFilter(self)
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
                item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled
                    | Qt.ItemFlag.ItemIsSelectable
                    | Qt.ItemFlag.ItemIsUserCheckable
                )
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
        cand_slot = parse_schedule(cand.get("schedule") or "")
        if not cand_slot.days:
            return None

        for other in self.selected_classes():
            other_slot = parse_schedule(other.get("schedule") or "")
            if not overlaps(cand_slot, other_slot):
                continue
            common_days = [d for d in DAY_CODES if d in (cand_slot.days & other_slot.days)]
            days_text = ", ".join(common_days)
            if (
                cand_slot.start is not None
                and cand_slot.end is not None
                and other_slot.start is not None
                and other_slot.end is not None
            ):
                t_cand = f"{_fmt_minutes(cand_slot.start)} - {_fmt_minutes(cand_slot.end)}"
                t_other = f"{_fmt_minutes(other_slot.start)} - {_fmt_minutes(other_slot.end)}"
                return (
                    f"Lớp '{cand['name']}' ({days_text} · {t_cand}) bị trùng lịch học "
                    f"với lớp '{other['name']}' ({days_text} · {t_other})."
                )
            return f"Lớp '{cand['name']}' bị trùng ngày học ({days_text}) với lớp '{other['name']}'."
        return None

    def _toggle_index(self, index) -> bool:
        if not index.isValid():
            return False
        item = self._model.itemFromIndex(index)
        if not item or not (item.flags() & Qt.ItemFlag.ItemIsUserCheckable):
            return False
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

    def eventFilter(self, obj, event):
        if obj == self.view().viewport() and event.type() == QEvent.Type.MouseButtonRelease:
            index = self.view().indexAt(event.position().toPoint())
            if self._toggle_index(index):
                return True
        if obj in (self.view(), self.view().viewport()) and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
                if self._toggle_index(self.view().currentIndex()):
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
        self.student = student
        compact = is_compact_screen(self.screen())
        self.setWindowTitle("Cập nhật hồ sơ học sinh" if student else "Thêm học sinh mới")
        self.setMinimumWidth(460 if compact else 540)
        layout = QVBoxLayout(self)
        if compact:
            layout.setContentsMargins(20, 16, 20, 16)
            layout.setSpacing(12)
        else:
            layout.setContentsMargins(28, 22, 28, 22)
            layout.setSpacing(16)

        header = QLabel("Cập nhật hồ sơ học sinh" if student else "Thêm học sinh mới")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet(
            f"font-size: {'17px' if compact else '19px'}; font-weight: 800; color: #0f172a; padding-bottom: 2px;"
        )
        layout.addWidget(header)

        form = QFormLayout()
        configure_form(form)

        self.name = QLineEdit(student["name"] if student else "")
        self.name.setPlaceholderText("Nhập họ và tên đầy đủ")
        self.phone = QLineEdit(student["phone"] if student else "")
        self.phone.setPlaceholderText("Ví dụ: 0905123456")
        self.phone.setValidator(QRegularExpressionValidator(QRegularExpression(r"\+?[0-9\s().-]{0,20}"), self.phone))
        self.guardian = QLineEdit(student["guardian"] if student else "")
        self.guardian.setPlaceholderText("Tên bố/mẹ hoặc người giám hộ")

        all_classes = self.storage.classes(active_only=False) if self.storage else []
        enrolled_ids = set(self.storage.student_class_ids(student["id"])) if (self.storage and student) else set()
        available_classes = [c for c in all_classes if c["active"] or c["id"] in enrolled_ids]
        self.class_picker = MultiClassComboBox(
            available_classes,
            enrolled_ids,
            placeholder="Chọn lớp học (Space / Enter hoặc click để tích chọn)…",
        )

        self.notes = QTextEdit(student["notes"] if student else "")
        self.notes.setFixedHeight(68 if compact else 84)

        add_aligned_row(form, "Họ và tên *", self.name)
        add_aligned_row(form, "Số điện thoại", self.phone)
        add_aligned_row(form, "Phụ huynh", self.guardian)
        add_aligned_row(form, "Lớp đăng ký", self.class_picker)
        add_aligned_row(form, "Ghi chú thêm", self.notes)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        style_dialog_buttons(buttons)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        fit_dialog_to_screen(self, 520 if compact else 560)

    def selected_class_ids(self) -> list[int]:
        return [c["id"] for c in self.class_picker.selected_classes()]

    def values(self):
        return {
            "name": self.name.text().strip(),
            "phone": self.phone.text().strip(),
            "guardian": self.guardian.text().strip(),
            "notes": self.notes.toPlainText().strip(),
        }

    def accept(self):
        name = self.name.text().strip()
        phone = self.phone.text().strip()
        if not name:
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập họ và tên học sinh.")
            return
        if self.storage:
            student_id = self.student["id"] if self.student else None
            try:
                dup = self.storage.find_duplicate_student(name, phone, exclude_id=student_id)
            except ValueError as error:
                QMessageBox.warning(self, "Thông tin chưa hợp lệ", str(error))
                return
            if dup:
                QMessageBox.warning(
                    self,
                    "Trùng học sinh",
                    f"Học sinh '{dup['name']}' với số điện thoại '{dup['phone']}' đã có trong hệ thống.",
                )
                return
            problems = self.storage.find_student_conflicts(student_id or 0, self.selected_class_ids())
            if problems:
                QMessageBox.warning(self, "Trùng lịch học", "\n".join(problems))
                return
        super().accept()


class ClassDialog(QDialog):
    def __init__(self, parent=None, class_record=None, storage=None):
        super().__init__(parent)
        self.storage = storage
        self.class_record = class_record
        compact = is_compact_screen(self.screen())
        self.setWindowTitle("Cập nhật lớp học" if class_record else "Tạo lớp học mới")
        self.setMinimumWidth(520 if compact else 600)
        layout = QVBoxLayout(self)
        if compact:
            layout.setContentsMargins(20, 14, 20, 14)
            layout.setSpacing(10)
        else:
            layout.setContentsMargins(28, 22, 28, 22)
            layout.setSpacing(16)

        header = QLabel("Cập nhật thông tin lớp" if class_record else "Tạo lớp học mới")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet(
            f"font-size: {'17px' if compact else '19px'}; font-weight: 800; color: #0f172a; padding-bottom: 2px;"
        )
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
        schedule_col = QVBoxLayout(schedule_box)
        schedule_col.setContentsMargins(0, 0, 0, 0)
        schedule_col.setSpacing(8)

        days_row = QHBoxLayout()
        days_row.setContentsMargins(0, 0, 0, 0)
        days_row.setSpacing(10)
        self.day_checks: dict[str, QCheckBox] = {}
        for code in DAY_CODES:
            cb = QCheckBox(code)
            cb.setStyleSheet("font-weight: 600; color: #334155;")
            self.day_checks[code] = cb
            days_row.addWidget(cb)
        days_row.addStretch(1)

        time_row = QHBoxLayout()
        time_row.setContentsMargins(0, 0, 0, 0)
        time_row.setSpacing(8)

        self.start_time = QTimeEdit(QTime(18, 0))
        self.start_time.setDisplayFormat("HH:mm")
        self.start_time.setMinimumHeight(32 if compact else 36)
        self.start_time.setMinimumWidth(112)

        dash_lbl = QLabel("đến")
        dash_lbl.setStyleSheet("color: #64748b; font-weight: 600;")

        self.end_time = QTimeEdit(QTime(19, 30))
        self.end_time.setDisplayFormat("HH:mm")
        self.end_time.setMinimumHeight(32 if compact else 36)
        self.end_time.setMinimumWidth(112)

        time_row.addWidget(self.start_time)
        time_row.addWidget(dash_lbl)
        time_row.addWidget(self.end_time)
        time_row.addStretch(1)

        schedule_col.addLayout(days_row)
        schedule_col.addLayout(time_row)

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

            slot = parse_schedule(class_record["schedule"] or "")
            for code, cb in self.day_checks.items():
                cb.setChecked(code in slot.days)
            if slot.start is not None and slot.end is not None:
                self.start_time.setTime(QTime(slot.start // 60, slot.start % 60))
                self.end_time.setTime(QTime(slot.end // 60, slot.end % 60))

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
        fit_dialog_to_screen(self, 560 if compact else 620)

    def values(self):
        picked_days = [code for code in DAY_CODES if self.day_checks[code].isChecked()]
        schedule_str = format_schedule(
            picked_days,
            self.start_time.time().toString("HH:mm"),
            self.end_time.time().toString("HH:mm"),
        )
        return {
            "name": self.name.text().strip(),
            "subject": self.subject.text().strip(),
            "grade": self.grade.text().strip(),
            "teacher": self.teacher.text().strip(),
            "location": self.location.text().strip(),
            "schedule": schedule_str,
            "monthly_fee": self.fee.value(),
        }

    def accept(self):
        if not self.name.text().strip() or not self.subject.text().strip():
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập tên lớp và môn học.")
            return
        if self.end_time.time() <= self.start_time.time():
            QMessageBox.warning(self, "Giờ học chưa hợp lệ", "Giờ ra phải lớn hơn giờ bắt đầu.")
            return
        if self.storage:
            data = self.values()
            current_id = self.class_record["id"] if self.class_record else None
            try:
                problems = self.storage.find_class_conflicts(
                    data["schedule"],
                    location=data["location"],
                    teacher=data["teacher"],
                    exclude_id=current_id,
                )
            except ValueError as error:
                QMessageBox.warning(self, "Lịch học không hợp lệ", str(error))
                return
            if problems:
                QMessageBox.warning(self, "Trùng lịch học", "\n".join(problems))
                return
        super().accept()


class RosterDialog(QDialog):
    def __init__(self, storage, class_id, class_name, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.class_id = class_id
        compact = is_compact_screen(self.screen())
        self.setWindowTitle(f"Danh sách lớp · {class_name}")
        self.setMinimumSize(460, 360)

        layout = QVBoxLayout(self)
        if compact:
            layout.setContentsMargins(20, 16, 20, 16)
            layout.setSpacing(12)
        else:
            layout.setContentsMargins(28, 22, 28, 22)
            layout.setSpacing(16)

        header = QLabel(f"Học sinh đang học lớp {class_name}")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet(
            f"font-size: {'17px' if compact else '19px'}; font-weight: 800; color: #0f172a; padding-bottom: 2px;"
        )
        layout.addWidget(header)

        self.enrolled = QListWidget()
        layout.addWidget(self.enrolled, 1)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.available = QComboBox()
        self.available.setMinimumHeight(32 if compact else 38)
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
        fit_dialog_to_screen(self, 520, 420 if compact else 480)

    def refresh(self):
        self.enrolled.clear()
        for student in self.storage.enrollment_students(self.class_id):
            label = f"{student['name']}   ·   {student['phone'] or 'Chưa có SĐT'}"
            self.enrolled.addItem(label)
            item = self.enrolled.item(self.enrolled.count() - 1)
            item.setData(Qt.ItemDataRole.UserRole, student["id"])
            item.setData(Qt.ItemDataRole.UserRole + 1, student["name"])
        self.available.clear()
        for student in self.storage.available_students(self.class_id):
            self.available.addItem(student["name"], student["id"])
        self.add_button.setEnabled(self.available.count() > 0)

    def add_student(self):
        student_id = self.available.currentData()
        if student_id is not None:
            try:
                self.storage.enroll_student(student_id, self.class_id)
                self.refresh()
            except ValueError as error:
                QMessageBox.warning(self, "Trùng lịch học", str(error))
            except sqlite3.Error:
                logging.exception("Lỗi CSDL khi thêm học sinh vào lớp")
                QMessageBox.critical(self, "Lỗi cơ sở dữ liệu", "Không thể ghi dữ liệu. Chi tiết đã được lưu vào nhật ký.")

    def remove_student(self):
        item = self.enrolled.currentItem()
        if not item:
            QMessageBox.information(self, "Chọn học sinh", "Hãy chọn một học sinh trong danh sách để xóa khỏi lớp.")
            return
        student_name = item.data(Qt.ItemDataRole.UserRole + 1) or item.text()
        reply = QMessageBox.question(
            self,
            "Xác nhận xóa khỏi lớp",
            f"Bạn có chắc muốn xóa học sinh '{student_name}' khỏi lớp này không?\n"
            "Lịch sử điểm danh và công nợ cũ vẫn được giữ nguyên.",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self.storage.remove_enrollment(item.data(Qt.ItemDataRole.UserRole), self.class_id)
            self.refresh()
        except (ValueError, sqlite3.Error):
            logging.exception("Lỗi CSDL khi xóa học sinh khỏi lớp")
            QMessageBox.critical(self, "Lỗi cơ sở dữ liệu", "Không thể ghi dữ liệu. Chi tiết đã được lưu vào nhật ký.")


class PaymentDialog(QDialog):
    def __init__(self, remaining: int, parent=None):
        super().__init__(parent)
        self.remaining = max(int(remaining), 0)
        compact = is_compact_screen(self.screen())
        self.setWindowTitle("Ghi nhận thanh toán học phí")
        self.setMinimumWidth(420 if compact else 480)

        layout = QVBoxLayout(self)
        if compact:
            layout.setContentsMargins(20, 16, 20, 16)
            layout.setSpacing(12)
        else:
            layout.setContentsMargins(28, 22, 28, 22)
            layout.setSpacing(16)

        header = QLabel("Ghi nhận thanh toán")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet(
            f"font-size: {'17px' if compact else '19px'}; font-weight: 800; color: #0f172a; padding-bottom: 2px;"
        )
        layout.addWidget(header)

        form = QFormLayout()
        configure_form(form)

        self.amount = QSpinBox()
        self.amount.setSingleStep(50_000)
        self.amount.setSuffix(" đ")
        if self.remaining > 0:
            self.amount.setRange(1, self.remaining)
            self.amount.setValue(self.remaining)
        else:
            self.amount.setRange(0, 0)
            self.amount.setValue(0)
            self.amount.setEnabled(False)

        self.paid_date = QDateEdit(QDate.currentDate())
        self.paid_date.setCalendarPopup(True)
        self.paid_date.setDisplayFormat("dd/MM/yyyy")
        self.paid_date.setMaximumDate(QDate.currentDate())

        self.method = QComboBox()
        self.method.addItems(["Tiền mặt", "Chuyển khoản", "Khác"])

        self.note = QLineEdit()
        self.note.setPlaceholderText("Ví dụ: Đóng đợt 1, mã giao dịch…")

        rem_text = money(self.remaining) if self.remaining > 0 else "0 đ (Đã thanh toán đủ)"
        rem_label = QLabel(rem_text)
        rem_label.setStyleSheet(
            f"font-weight: 700; color: {'#b91c1c' if self.remaining > 0 else '#15803d'}; font-size: 16px;"
        )

        add_aligned_row(form, "Số tiền còn thiếu", rem_label)
        add_aligned_row(form, "Số tiền thực thu", self.amount)
        add_aligned_row(form, "Ngày thu", self.paid_date)
        add_aligned_row(form, "Hình thức thu", self.method)
        add_aligned_row(form, "Ghi chú thêm", self.note)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        style_dialog_buttons(buttons)
        save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
        if save_btn and self.remaining <= 0:
            save_btn.setEnabled(False)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        fit_dialog_to_screen(self, 450 if compact else 480)

    def formatted_note(self) -> str:
        method = self.method.currentText().strip()
        extra = self.note.text().strip()
        return f"{method} · {extra}" if extra else method

    def paid_at_iso(self) -> str:
        day_str = self.paid_date.date().toString("yyyy-MM-dd")
        time_str = QTime.currentTime().toString("HH:mm:ss")
        return f"{day_str} {time_str}"


class PaymentHistoryDialog(QDialog):
    def __init__(self, storage, charge: dict, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.charge = charge
        self.changed = False

        self.setWindowTitle("Lịch sử thu học phí")
        compact = is_compact_screen(self.screen())
        self.setMinimumSize(540, 320)

        layout = QVBoxLayout(self)
        layout.setSpacing(10 if compact else 12)
        layout.setContentsMargins(16, 14, 16, 14) if compact else layout.setContentsMargins(18, 18, 18, 18)

        title = QLabel(f"Học sinh: <b>{charge['student_name']}</b>  ·  Lớp: <b>{charge['class_name']}</b>")
        title.setStyleSheet("font-size: 14px; color: #0f172a;")
        layout.addWidget(title)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Thời gian thu", "Số tiền", "Hình thức / Ghi chú", "Trạng thái"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(38)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._update_void_button)
        layout.addWidget(self.table, 1)

        footer = QHBoxLayout()
        self.void_button = QPushButton("Hủy khoản thu")
        self.void_button.setEnabled(False)
        self.void_button.clicked.connect(self.void_selected)

        close_button = QPushButton("Đóng")
        close_button.setObjectName("primaryButton")
        close_button.clicked.connect(self.accept)

        footer.addWidget(self.void_button)
        footer.addStretch(1)
        footer.addWidget(close_button)
        layout.addLayout(footer)

        self.reload()
        fit_dialog_to_screen(self, 620, 360 if compact else 400)

    def reload(self):
        rows = self.storage.payments_for_charge(self.charge["id"])
        self.table.setRowCount(len(rows))
        for r, item in enumerate(rows):
            is_voided = item["voided_at"] is not None

            c_time = QTableWidgetItem(item["paid_at"])
            c_time.setData(Qt.ItemDataRole.UserRole, item["id"])
            c_time.setData(Qt.ItemDataRole.UserRole + 1, is_voided)

            c_amount = QTableWidgetItem(money(item["amount"]))
            c_note = QTableWidgetItem(item["note"] or "—")
            c_status = QTableWidgetItem(
                f"Đã hủy ({item['voided_at']})" if is_voided else "Hợp lệ"
            )
            c_status.setForeground(QColor("#b91c1c" if is_voided else "#15803d"))

            for col_idx, cell in enumerate((c_time, c_amount, c_note, c_status)):
                if is_voided and col_idx < 3:
                    cell.setForeground(QColor("#94a3b8"))
                self.table.setItem(r, col_idx, cell)

        self._update_void_button()

    def _update_void_button(self):
        row = self.table.currentRow()
        if row < 0:
            self.void_button.setEnabled(False)
            return
        is_voided = bool(self.table.item(row, 0).data(Qt.ItemDataRole.UserRole + 1))
        self.void_button.setEnabled(not is_voided)

    def void_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return
        payment_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        amount_text = self.table.item(row, 1).text()
        reply = QMessageBox.question(
            self,
            "Xác nhận hủy khoản thu",
            f"Bạn có chắc muốn hủy khoản thu <b>{amount_text}</b> này không?<br>"
            "Số tiền sẽ được cộng lại vào phần còn thiếu của học sinh.",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self.storage.void_payment(payment_id)
            self.changed = True
            self.reload()
        except ValueError as error:
            QMessageBox.warning(self, "Không thể hủy", str(error))
        except sqlite3.Error:
            logging.exception("Lỗi CSDL khi hủy khoản thu")
            QMessageBox.critical(self, "Lỗi cơ sở dữ liệu", "Không thể ghi dữ liệu. Chi tiết đã được lưu vào nhật ký.")