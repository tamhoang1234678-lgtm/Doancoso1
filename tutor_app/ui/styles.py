APP_STYLE = """
QMainWindow, QWidget {
    background: #f4f6f9;
    color: #0f172a;
    font-family: 'SF Pro Text', 'Helvetica Neue', 'Segoe UI', Arial, sans-serif;
    font-size: 14px;
}
QLabel {
    background: transparent;
}
#sidebar {
    background: #ffffff;
    border-right: 1px solid #e2e8f0;
}
#brand {
    color: #0f766e;
    font-size: 24px;
    font-weight: 800;
    padding: 0 6px;
}
#brandSub {
    color: #475569;
    font-size: 13.5px;
    font-weight: 500;
    padding: 2px 6px 0 6px;
}
QPushButton#navButton {
    color: #475569;
    background: transparent;
    border: none;
    border-radius: 10px;
    text-align: left;
    padding: 13px 14px;
    font-size: 14.5px;
    font-weight: 400;
}
QPushButton#navButton:hover {
    background: #f1f5f9;
    color: #0f172a;
}
QPushButton#navButton:checked {
    background: #ccfbf1;
    color: #0f766e;
    font-weight: 500;
}
#pageTitle {
    color: #0f172a;
    font-size: 26px;
    font-weight: 800;
}
#subtitle {
    color: #64748b;
    font-size: 14px;
}
#sectionTitle {
    color: #0f172a;
    font-size: 16px;
    font-weight: 700;
}
#cardLabel {
    color: #64748b;
    font-size: 13px;
    font-weight: 600;
}
#metricCard, #toolbarCard, #contentCard, #detailCard {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
}
QLineEdit, QComboBox, QDateEdit, QTimeEdit, QSpinBox, QTextEdit {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 8px 12px;
    min-height: 22px;
    font-size: 14px;
    color: #0f172a;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QTimeEdit:focus, QSpinBox:focus, QTextEdit:focus {
    border: 1.5px solid #0f766e;
}
QComboBox::drop-down, QDateEdit::drop-down, QTimeEdit::drop-down {
    border: none;
    width: 24px;
}
QPushButton {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 9px 15px;
    color: #1e293b;
    font-size: 13.5px;
    font-weight: 600;
}
QPushButton:hover {
    background: #f8fafc;
    border-color: #94a3b8;
}
QPushButton#primaryButton {
    background: #0f766e;
    color: #ffffff;
    border: 1px solid #0f766e;
    padding: 10px 18px;
    font-weight: 700;
}
QPushButton#primaryButton:hover {
    background: #115e59;
}
QPushButton#primaryButton:disabled {
    background: #94a3b8;
    border-color: #94a3b8;
}
QTableWidget {
    background: #ffffff;
    border: none;
    border-radius: 12px;
    font-size: 14px;
    selection-background-color: #f0fdfa;
    selection-color: #0f172a;
}
QHeaderView::section {
    background: #f8fafc;
    color: #475569;
    font-size: 13px;
    font-weight: 700;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    padding: 12px 10px;
}
QTableWidget::item {
    padding: 8px 10px;
    border-bottom: 1px solid #f1f5f9;
}
QListWidget {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 6px;
    font-size: 14px;
}
QListWidget::item {
    padding: 8px 10px;
    border-radius: 6px;
}
QListWidget::item:selected {
    background: #ccfbf1;
    color: #0f766e;
}
"""