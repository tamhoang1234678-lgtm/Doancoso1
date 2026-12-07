from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QVBoxLayout

from ..common import Page, make_metric_row, make_table, money, put, put_badge
from ..styles import is_compact_screen


class DashboardPage(Page):
    def __init__(self, storage):
        super().__init__("Tổng quan", "Theo dõi nhanh sĩ số, lớp học và tình hình thu học phí.")
        self.storage = storage
        compact = is_compact_screen()
        cards_layout, self.cards = make_metric_row([
            ("Học sinh đang học", "#0f766e"),
            ("Lớp đang mở", "#0369a1"),
            ("Đã thu tháng này", "#15803d"),
            ("Còn cần thu", "#b45309"),
        ])
        self.root.addLayout(cards_layout)

        panel = QFrame()
        panel.setObjectName("contentCard")
        panel_layout = QVBoxLayout(panel)
        if compact:
            panel_layout.setContentsMargins(14, 12, 14, 12)
            panel_layout.setSpacing(10)
        else:
            panel_layout.setContentsMargins(20, 16, 20, 18)
            panel_layout.setSpacing(14)

        header_row = QHBoxLayout()
        header_row.setSpacing(10)

        section = QLabel("Lịch học hôm nay")
        section.setObjectName("sectionTitle")
        header_row.addWidget(section)
        header_row.addStretch(1)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Tìm theo lớp, môn, lịch hoặc địa điểm…")
        self.search_input.setMinimumWidth(180)
        self.search_input.setMaximumWidth(280)
        self.search_input.textChanged.connect(self.refresh)
        header_row.addWidget(self.search_input)

        self.sort_select = QComboBox()
        self.sort_select.setMinimumWidth(165)
        self.sort_select.addItem("Sắp xếp: Mặc định", "default")
        self.sort_select.addItem("Theo lớp học (A → Z)", "name")
        self.sort_select.addItem("Theo môn học (A → Z)", "subject")
        self.sort_select.addItem("Theo lịch học", "schedule")
        self.sort_select.addItem("Theo địa điểm", "location")
        self.sort_select.currentIndexChanged.connect(self.refresh)
        header_row.addWidget(self.sort_select)

        panel_layout.addLayout(header_row)

        self.today_table = make_table(["Lớp học", "Môn học", "Lịch học", "Địa điểm", "Sĩ số"])
        self.today_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.today_table.setColumnWidth(4, 118)
        panel_layout.addWidget(self.today_table, 1)
        self.root.addWidget(panel, 1)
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