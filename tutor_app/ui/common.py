import functools
import logging
import sqlite3

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


def money(value) -> str:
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
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(24, 22, 24, 22)
        self.root.setSpacing(18)

        header = QVBoxLayout()
        header.setSpacing(4)
        self.title = QLabel(title)
        self.title.setObjectName("pageTitle")
        header.addWidget(self.title)
        if subtitle:
            label = QLabel(subtitle)
            label.setObjectName("subtitle")
            header.addWidget(label)
        self.root.addLayout(header)