from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QHeaderView, QMessageBox, QPushButton, QVBoxLayout

from ...dialogs import ClassDialog, RosterDialog
from ..common import Page, guarded, make_table, money, put, put_badge
from ..styles import is_compact_screen


class ClassesPage(Page):
    def __init__(self, storage):
        super().__init__("Lớp học", "Tạo lớp mới, sắp xếp lịch học và xếp học sinh vào lớp.")
        self.storage = storage
        compact = is_compact_screen()

        toolbar_card = QFrame()
        toolbar_card.setObjectName("toolbarCard")
        toolbar = QHBoxLayout(toolbar_card)
        toolbar.setContentsMargins(12, 9, 12, 9) if compact else toolbar.setContentsMargins(16, 12, 16, 12)
        toolbar.setSpacing(10 if compact else 12)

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
        self.root.addWidget(toolbar_card)

        table_card = QFrame()
        table_card.setObjectName("contentCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        self.table = make_table(["Tên lớp", "Môn / khối", "Lịch học", "Địa điểm", "Sĩ số", "Học phí / tháng", "Trạng thái"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 112)
        self.table.setColumnWidth(5, 125)
        self.table.setColumnWidth(6, 102)
        self.table.doubleClicked.connect(self.edit_class)
        self.table.activated.connect(self.edit_class)
        self.table.itemSelectionChanged.connect(self.update_actions)
        table_layout.addWidget(self.table)
        self.root.addWidget(table_card, 1)
        self.refresh()

    def selected(self) -> int | None:
        row = self.table.currentRow()
        if row < 0 or not self.table.item(row, 0):
            return None
        return self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)

    def update_actions(self):
        class_id = self.selected()
        record = self.storage.get_class(class_id) if class_id is not None else None
        has_record = record is not None
        self.roster_button.setEnabled(has_record)
        self.edit_button.setEnabled(has_record)
        self.toggle_button.setEnabled(has_record)
        self.toggle_button.setText("Đóng lớp" if (record and record["active"]) else "Mở lại lớp")

    def refresh(self):
        current_id = self.selected()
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

    @guarded
    def add_class(self):
        dialog = ClassDialog(self, storage=self.storage)
        if dialog.exec() == ClassDialog.DialogCode.Accepted:
            self.storage.add_class(**dialog.values())
            self.refresh()

    @guarded
    def edit_class(self, *_):
        class_id = self.selected()
        if class_id is None:
            return
        record = self.storage.get_class(class_id)
        if not record:
            return
        dialog = ClassDialog(self, record, storage=self.storage)
        if dialog.exec() == ClassDialog.DialogCode.Accepted:
            self.storage.update_class(class_id, **dialog.values())
            self.refresh()

    @guarded
    def toggle_class(self):
        class_id = self.selected()
        if class_id is None:
            return
        record = self.storage.get_class(class_id)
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
        class_id = self.selected()
        if class_id is None:
            return
        record = self.storage.get_class(class_id)
        if record:
            RosterDialog(self.storage, class_id, record["name"], self).exec()
            self.refresh()