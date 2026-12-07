from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import QDateEdit, QFrame, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QVBoxLayout

from ...dialogs import PaymentDialog, PaymentHistoryDialog
from ..common import Page, guarded, make_metric_row, make_table, money, put, put_badge
from ..styles import is_compact_screen


class TuitionPage(Page):
    def __init__(self, storage):
        super().__init__("Học phí", "Quản lý công nợ học phí và ghi nhận thanh toán theo tháng.")
        self.storage = storage
        compact = is_compact_screen()

        toolbar_card = QFrame()
        toolbar_card.setObjectName("toolbarCard")
        toolbar = QHBoxLayout(toolbar_card)
        toolbar.setContentsMargins(12, 9, 12, 9) if compact else toolbar.setContentsMargins(16, 12, 16, 12)
        toolbar.setSpacing(10 if compact else 12)

        lbl_month = QLabel("Kỳ học phí tháng:")
        lbl_month.setStyleSheet("font-weight: 700; color: #334155;")
        self.month = QDateEdit()
        self.month.setCalendarPopup(True)
        self.month.setDisplayFormat("MM/yyyy")
        self.month.setDate(QDate.currentDate())
        self.month.setMinimumWidth(120)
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
        self.root.addWidget(toolbar_card)

        cards_layout, self.cards = make_metric_row([
            ("Tổng phải thu", "#0f172a"),
            ("Đã thu", "#15803d"),
            ("Còn thiếu", "#b91c1c"),
        ])
        self.root.addLayout(cards_layout)

        table_card = QFrame()
        table_card.setObjectName("contentCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)
        self.table = make_table(["Học sinh", "Lớp học", "Mức học phí", "Đã đóng", "Còn thiếu", "Trạng thái"])
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(5, 130)
        self.table.doubleClicked.connect(self.show_history)
        self.table.activated.connect(self.show_history)
        table_layout.addWidget(self.table)
        self.root.addWidget(table_card, 1)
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