from PySide6.QtGui import QGuiApplication


def is_compact_screen(screen=None) -> bool:
    if screen is None:
        screen = QGuiApplication.primaryScreen()
    if screen is None:
        return False
    avail = screen.availableGeometry()
    return avail.width() <= 1360 or avail.height() <= 760


def build_app_style(compact: bool = False) -> str:
    base_font = "13px" if compact else "14px"
    brand_font = "20px" if compact else "23px"
    brand_sub_font = "12px" if compact else "13px"
    nav_pad = "8px 10px" if compact else "11px 14px"
    nav_font = "13.5px" if compact else "14.5px"
    title_font = "20px" if compact else "25px"
    subtitle_font = "12.5px" if compact else "14px"
    section_font = "14.5px" if compact else "16px"
    card_label_font = "12px" if compact else "13px"
    input_pad = "5px 10px" if compact else "7px 12px"
    input_min_h = "18px" if compact else "22px"
    btn_pad = "6px 12px" if compact else "8px 15px"
    btn_font = "12.5px" if compact else "13.5px"
    primary_pad = "7px 14px" if compact else "9px 18px"
    header_pad = "8px 8px" if compact else "11px 10px"
    header_font = "12px" if compact else "13px"
    cell_pad = "5px 8px" if compact else "7px 10px"
    table_font = "13px" if compact else "14px"

    return f"""
QMainWindow, QWidget {{
    background: #f4f6f9;
    color: #0f172a;
    font-family: 'Segoe UI', 'SF Pro Text', 'Helvetica Neue', Arial, sans-serif;
    font-size: {base_font};
}}
QLabel {{
    background: transparent;
}}
#sidebar {{
    background: #ffffff;
    border-right: 1px solid #e2e8f0;
}}
#brand {{
    color: #0f766e;
    font-size: {brand_font};
    font-weight: 800;
    padding: 0 6px;
}}
#brandSub {{
    color: #475569;
    font-size: {brand_sub_font};
    font-weight: 500;
    padding: 2px 6px 0 6px;
}}
QPushButton#navButton {{
    color: #475569;
    background: transparent;
    border: none;
    border-radius: 9px;
    text-align: left;
    padding: {nav_pad};
    font-size: {nav_font};
    font-weight: 400;
}}
QPushButton#navButton:hover {{
    background: #f1f5f9;
    color: #0f172a;
}}
QPushButton#navButton:checked {{
    background: #ccfbf1;
    color: #0f766e;
    font-weight: 500;
}}
#pageTitle {{
    color: #0f172a;
    font-size: {title_font};
    font-weight: 800;
}}
#subtitle {{
    color: #64748b;
    font-size: {subtitle_font};
}}
#sectionTitle {{
    color: #0f172a;
    font-size: {section_font};
    font-weight: 700;
}}
#cardLabel {{
    color: #64748b;
    font-size: {card_label_font};
    font-weight: 600;
}}
#metricCard, #toolbarCard, #contentCard, #detailCard {{
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
}}
QLineEdit, QComboBox, QDateEdit, QTimeEdit, QSpinBox, QTextEdit {{
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: {input_pad};
    min-height: {input_min_h};
    font-size: {base_font};
    color: #0f172a;
}}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QTimeEdit:focus, QSpinBox:focus, QTextEdit:focus {{
    border: 1.5px solid #0f766e;
}}
QComboBox::drop-down, QDateEdit::drop-down, QTimeEdit::drop-down {{
    border: none;
    width: 24px;
}}
QPushButton {{
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: {btn_pad};
    color: #1e293b;
    font-size: {btn_font};
    font-weight: 600;
}}
QPushButton:hover {{
    background: #f8fafc;
    border-color: #94a3b8;
}}
QPushButton#primaryButton {{
    background: #0f766e;
    color: #ffffff;
    border: 1px solid #0f766e;
    padding: {primary_pad};
    font-weight: 700;
}}
QPushButton#primaryButton:hover {{
    background: #115e59;
}}
QPushButton#primaryButton:disabled {{
    background: #94a3b8;
    border-color: #94a3b8;
}}
QTableWidget {{
    background: #ffffff;
    border: none;
    border-radius: 12px;
    font-size: {table_font};
    selection-background-color: #f0fdfa;
    selection-color: #0f172a;
}}
QHeaderView::section {{
    background: #f8fafc;
    color: #475569;
    font-size: {header_font};
    font-weight: 700;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    padding: {header_pad};
}}
QTableWidget::item {{
    padding: {cell_pad};
    border-bottom: 1px solid #f1f5f9;
}}
QListWidget {{
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px;
    font-size: {base_font};
}}
QListWidget::item {{
    padding: 6px 10px;
    border-radius: 6px;
}}
QListWidget::item:selected {{
    background: #ccfbf1;
    color: #0f766e;
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px 0;
}}
QScrollBar::handle:vertical {{
    background: #cbd5e1;
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: #94a3b8;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""


APP_STYLE = build_app_style(compact=False)
