from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...schedule import parse_schedule
from ..common import Page, guarded, make_metric_row, make_table, put
from ..styles import is_compact_screen


class StatusSelectButton(QPushButton):
    OPTIONS = [
        ("Đi học", "present", "#dcfce7", "#15803d", "#86efac"),
        ("Đi trễ", "late", "#ffedd5", "#c2410c", "#fdba74"),
        ("Vắng", "absent", "#fee2e2", "#b91c1c", "#fca5a5"),
        ("Vắng phép", "excused", "#e0f2fe", "#0369a1", "#7dd3fc"),
    ]

    def __init__(self, current_value="present", on_change=None):
        super().__init__()
        compact = is_compact_screen()
        self.on_change = on_change
        self._value = "present"
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(32 if compact else 36)

        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px; }"
            "QMenu::item { padding: 7px 16px; border-radius: 6px; color: #0f172a; font-size: 13px; font-weight: 600; }"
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
        compact = is_compact_screen()
        self._dirty = False
        self._current_class_id = None
        self._current_day = QDate.currentDate()

        toolbar_card = QFrame()
        toolbar_card.setObjectName("toolbarCard")
        toolbar = QHBoxLayout(toolbar_card)
        toolbar.setContentsMargins(12, 9, 12, 9) if compact else toolbar.setContentsMargins(16, 12, 16, 12)
        toolbar.setSpacing(10 if compact else 14)

        self.class_select = QComboBox()
        self.class_select.setMinimumWidth(180)
        self.class_select.currentIndexChanged.connect(self._on_class_changed)

        self.day = QDateEdit()
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("dd/MM/yyyy")
        self.day.setDate(self._current_day)
        self.day.setMaximumDate(QDate.currentDate())
        self.day.setMinimumWidth(130)
        self.day.dateChanged.connect(self._on_day_changed)

        self.mark_all_present_button = QPushButton("Đánh dấu tất cả có mặt")
        self.mark_all_present_button.clicked.connect(self.mark_all_present)

        lbl_class = QLabel("Lớp học:")
        lbl_class.setStyleSheet("font-weight: 700; color: #334155;")
        lbl_day = QLabel("Ngày học:")
        lbl_day.setStyleSheet("font-weight: 700; color: #334155;")

        toolbar.addWidget(lbl_class)
        toolbar.addWidget(self.class_select, 1)
        toolbar.addSpacing(4 if compact else 8)
        toolbar.addWidget(lbl_day)
        toolbar.addWidget(self.day)
        toolbar.addWidget(self.mark_all_present_button)
        self.root.addWidget(toolbar_card)

        self.schedule_warning = QLabel("")
        self.schedule_warning.setWordWrap(True)
        self.schedule_warning.setStyleSheet(
            "background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; "
            "border-radius: 8px; padding: 7px 12px; font-weight: 600;"
        )
        self.schedule_warning.setVisible(False)
        self.root.addWidget(self.schedule_warning)

        cards_layout, self.cards = make_metric_row([
            ("Tổng sĩ số", "#0f172a"),
            ("Đi học", "#15803d"),
            ("Đi trễ", "#d97706"),
            ("Vắng", "#b91c1c"),
            ("Vắng phép", "#0369a1"),
        ])
        self.root.addLayout(cards_layout)

        table_card = QFrame()
        table_card.setObjectName("contentCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        self.table = make_table(["Họ và tên học sinh", "Số điện thoại", "Trạng thái điểm danh", "Ghi chú buổi học"])
        self.table.verticalHeader().setDefaultSectionSize(46 if compact else 54)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(1, 130 if compact else 150)
        self.table.setColumnWidth(2, 165 if compact else 190)

        table_layout.addWidget(self.table)
        self.root.addWidget(table_card, 1)

        self.save_button = QPushButton("✓  Lưu bảng điểm danh")
        self.save_button.setObjectName("primaryButton")
        self.save_button.clicked.connect(self.save)
        self.root.addWidget(self.save_button, alignment=Qt.AlignmentFlag.AlignRight)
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
        compact = is_compact_screen()
        for row, record in enumerate(records):
            put(self.table, row, 0, record["name"], record["student_id"])
            put(self.table, row, 1, record["phone"] or "—")

            holder = QWidget()
            holder.setStyleSheet("background: transparent;")
            h_layout = QHBoxLayout(holder)
            h_layout.setContentsMargins(10, 6, 10, 6) if compact else h_layout.setContentsMargins(14, 8, 14, 8)
            select_btn = StatusSelectButton(record["status"], on_change=self._on_row_edited)
            h_layout.addWidget(select_btn)
            self.table.setCellWidget(row, 2, holder)

            note_holder = QWidget()
            note_holder.setStyleSheet("background: transparent;")
            n_layout = QHBoxLayout(note_holder)
            n_layout.setContentsMargins(10, 6, 10, 6) if compact else n_layout.setContentsMargins(14, 8, 14, 8)
            note_input = QLineEdit(record["note"] or "")
            note_input.setPlaceholderText("Nhập ghi chú…")
            note_input.setFixedHeight(32 if compact else 36)
            note_input.setStyleSheet(
                "QLineEdit { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; "
                "padding: 3px 9px; font-size: 13px; color: #0f172a; }"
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