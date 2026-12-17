from core.centers_db import ROOT


def theme(dark):
    check = (ROOT / "ui/check.svg").as_posix()
    down = (ROOT / "ui/down.svg").as_posix()
    bg, card, text, muted, line, accent, tint, hover, warn = (
        (
            "#111a27",
            "#1a2738",
            "#f2f6fd",
            "#a7b9d1",
            "#304158",
            "#86b6ff",
            "#203956",
            "#293c54",
            "#ffcd73",
        )
        if dark
        else (
            "#f2f5f9",
            "#ffffff",
            "#162b46",
            "#556d86",
            "#dae3ed",
            "#145fbc",
            "#e5effd",
            "#edf3fb",
            "#955808",
        )
    )
    return f"""
    QWidget {{font: 10pt 'Segoe UI';color:{text};}}
    QMainWindow,QDialog,QWidget#surface,QScrollArea,QStackedWidget {{background:{bg};}}
    QFrame#rail {{background:#10233f;border-radius:14px;}}
    QLabel {{background:transparent;}}
    QLabel#brand {{font:700 15pt 'Segoe UI';color:#ffffff;}}
    QLabel#mark {{font:700 10pt 'Segoe UI';color:#10233f;background:#ffcf32;border-radius:6px;padding:3px 7px;}}
    QLabel#railnote {{color:#9cb4d3;font-size:9pt;}}
    QLabel#title {{font:650 19pt 'Segoe UI';}}
    QLabel#section {{font:650 12pt 'Segoe UI';}}
    QLabel#value {{font:650 13pt 'Segoe UI';}}
    QLabel#muted {{color:{muted};font-size:9.5pt;}}
    QLabel#success {{background:{"#143e37" if dark else "#e1f6ec"};color:{"#78e7c2" if dark else "#137450"};font-weight:600;border-radius:6px;padding:5px 9px;}}
    QLabel#blue {{color:{accent};font-weight:600;}}
    QLabel#badge {{color:{accent};font:600 9pt 'Segoe UI';background:{tint};border-radius:6px;padding:5px 9px;}}
    QLabel#warn {{font-weight:600;color:{warn};}}
    QFrame#card,QFrame#eta,QFrame#latest {{background:{card};border:1px solid {line};border-radius:12px;}}
    QFrame#latest {{border-left:4px solid #2685db;}}
    QFrame#eta {{border-left:4px solid #f6bd23;}}
    QPushButton,QLineEdit,QComboBox,QPlainTextEdit,QListWidget,QTableWidget,QTextBrowser {{
        background:{card};border:1px solid {line};padding:7px 10px;border-radius:7px;}}
    QPushButton {{font-weight:550;min-height:18px;}}
    QPushButton:hover {{background:{hover};border-color:{accent};}}
    QPushButton:disabled {{color:{muted};}}
    QPushButton#primary {{background:#1b64c9;color:white;border:1px solid #1b64c9;font-weight:600;}}
    QPushButton#primary:hover {{background:#1354ad;}}
    QPushButton#nav {{border:0;background:transparent;color:#dae6fa;text-align:left;padding:10px 8px;}}
    QPushButton#nav:hover {{background:#1c375b;}}
    QPushButton#nav:checked {{background:#25466f;color:white;border-left:3px solid #ffd23c;}}
    QPushButton#text {{background:transparent;border:0;color:{accent};padding:2px;}}
    QPushButton#text:hover {{text-decoration:underline;}}
    QPlainTextEdit {{font:10pt 'Cascadia Mono','Consolas';}}
    QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus {{border-bottom:2px solid {accent};}}
    QComboBox QAbstractItemView,QListWidget,QHeaderView::section {{background:{card};color:{text};selection-background-color:#2467ba;selection-color:white;}}
    QHeaderView::section {{background:{tint};padding:6px;border:0;}}
    QListWidget::item {{padding:7px;border-radius:5px;}}
    QListWidget::item:selected {{background:#2467ba;color:white;}}
    QScrollBar:vertical {{background:transparent;width:10px;}}
    QScrollBar::handle:vertical {{background:{line};border-radius:4px;min-height:30px;}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    QCheckBox {{spacing:6px;}}
    QComboBox::drop-down {{border:0;width:22px;}}
    QComboBox::down-arrow {{image:url("{down}");width:12px;height:12px;}}
    QCheckBox::indicator {{width:14px;height:14px;background:{card};border-radius:4px;border:1px solid {muted};}}
    QCheckBox::indicator:checked {{background:#2067ce;border-color:#2067ce;image:url("{check}");}}
    QToolTip {{color:{text};background:{card};padding:6px;border:1px solid {line};}}
    """
