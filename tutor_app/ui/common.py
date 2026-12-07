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
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .styles import is_compact_screen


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
    compact = is_compact_screen()
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(42 if compact else 50)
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
    compact = is_compact_screen()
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
    layout.setContentsMargins(4, 3, 4, 3) if compact else layout.setContentsMargins(6, 5, 6, 5)
    layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
    badge = QLabel(text)
    pad = "3px 9px" if compact else "4px 12px"
    font_px = "11.5px" if compact else "12px"
    badge.setStyleSheet(
        f"background: {bg}; color: {fg}; border-radius: 10px; "
        f"padding: {pad}; font-weight: 700; font-size: {font_px};"
    )
    layout.addWidget(badge)
    table.setCellWidget(row, col, container)


def make_metric_row(items):
    compact = is_compact_screen()
    layout = QHBoxLayout()
    layout.setSpacing(12 if compact else 16)
    labels = []
    for title, accent in items:
        card = QFrame()
        card.setObjectName("metricCard")
        card_layout = QVBoxLayout(card)
        if compact:
            card_layout.setContentsMargins(14, 10, 14, 10)
            card_layout.setSpacing(3)
        else:
            card_layout.setContentsMargins(20, 14, 20, 14)
            card_layout.setSpacing(5)
        card_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        small = QLabel(title)
        small.setObjectName("cardLabel")
        small.setAlignment(Qt.AlignmentFlag.AlignCenter)

        value = QLabel("0")
        value.setObjectName("metricValue")
        value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        val_size = "19px" if compact else "24px"
        value.setStyleSheet(f"color: {accent}; font-size: {val_size}; font-weight: 800;")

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
        compact = is_compact_screen()
        self.counts = {"present": 0, "late": 0, "excused": 0, "absent": 0}
        self.setFixedHeight(92 if compact else 124)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setStyleSheet("background: transparent;")

    def set_counts(self, counts: dict):
        self.counts = {key: int(counts.get(key, 0)) for key, _, _ in self.ITEMS}
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        total = sum(self.counts.values())
        pie_size = max(56, min(78, self.height() - 12, int(self.width() * 0.35)))
        pie_rect = QRectF(2, (self.height() - pie_size) / 2, pie_size, pie_size)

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

        legend_x = int(pie_rect.right()) + 10
        row_step = max(19, min(24, (self.height() - 6) // len(self.ITEMS)))
        total_legend_h = row_step * len(self.ITEMS)
        y = int((self.height() - total_legend_h) / 2) + int(row_step * 0.72)

        font = painter.font()
        font.setPixelSize(11 if self.width() < 235 else 12)
        painter.setFont(font)

        for key, label, hex_color in self.ITEMS:
            val = self.counts[key]
            pct = round((val / total) * 100) if total > 0 else 0
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(hex_color))
            painter.drawEllipse(legend_x, y - 7, 7, 7)

            painter.setPen(QColor("#334155"))
            painter.drawText(legend_x + 12, y, f"{label}: {val} ({pct}%)")
            y += row_step


class Page(QWidget):
    def __init__(self, title, subtitle=""):
        super().__init__()
        compact = is_compact_screen()
        self.root = QVBoxLayout(self)
        if compact:
            self.root.setContentsMargins(16, 12, 16, 12)
            self.root.setSpacing(11)
        else:
            self.root.setContentsMargins(24, 20, 24, 20)
            self.root.setSpacing(16)

        header = QVBoxLayout()
        header.setSpacing(2 if compact else 4)
        self.title = QLabel(title)
        self.title.setObjectName("pageTitle")
        header.addWidget(self.title)
        if subtitle:
            label = QLabel(subtitle)
            label.setObjectName("subtitle")
            header.addWidget(label)
        self.root.addLayout(header)
