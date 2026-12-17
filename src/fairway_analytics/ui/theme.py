"""Application colours and Qt stylesheet."""

from __future__ import annotations

COLORS = {
    "page": "#F3F5F2",
    "surface": "#FFFFFF",
    "border": "#E0E6E1",
    "border_strong": "#C9D3CC",
    "ink": "#1C2B22",
    "ink_secondary": "#5F6B64",
    "ink_muted": "#8A958F",
    "primary": "#1F7A4D",
    "primary_hover": "#186A42",
    "primary_pressed": "#13583A",
    "primary_soft": "#E6F2EB",
    "sidebar": "#123A28",
    "sidebar_hover": "#1A4A34",
    "sidebar_active": "#22593F",
    "sidebar_text": "#CFE0D5",
    "accent": "#C9A227",  # restrained gold accent
    "danger": "#B8322A",
    "danger_soft": "#FBEDEB",
    "warning_soft": "#FFF6DF",
    "warning_border": "#EFD48A",
    "good": "#1E7B3A",
    "bad": "#B8322A",
}


def stylesheet() -> str:
    c = COLORS
    return f"""
    QWidget {{
        color: {c['ink']};
        font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
        font-size: 10pt;
    }}
    QMainWindow, #Page, QScrollArea, #ScrollContent {{ background: {c['page']}; }}
    QScrollArea {{ border: none; }}
    QToolTip {{
        background: {c['surface']}; color: {c['ink']};
        border: 1px solid {c['border_strong']}; padding: 6px; border-radius: 6px;
    }}

    /* Sidebar */
    #Sidebar {{ background: {c['sidebar']}; }}
    #Sidebar QLabel {{ color: {c['sidebar_text']}; }}
    #AppTitle {{ color: #FFFFFF; font-size: 14pt; font-weight: 600; }}
    #AppSubtitle {{ color: #8FB39D; font-size: 8.5pt; }}
    #NavButton {{
        background: transparent; color: {c['sidebar_text']}; border: none;
        border-left: 3px solid transparent; border-radius: 0;
        text-align: left; padding: 11px 18px; font-size: 10.5pt;
    }}
    #NavButton:hover {{ background: {c['sidebar_hover']}; color: #FFFFFF; }}
    #NavButton:checked {{
        background: {c['sidebar_active']}; color: #FFFFFF; font-weight: 600;
        border-left: 3px solid {c['accent']};
    }}
    #SidebarFooter {{ color: #7FA08C; font-size: 8.5pt; }}

    /* Typography */
    #PageTitle {{ font-size: 19pt; font-weight: 600; }}
    #PageSubtitle {{ color: {c['ink_secondary']}; font-size: 10pt; }}
    #SectionTitle {{ font-size: 12.5pt; font-weight: 600; margin-top: 6px; }}
    #CardTitle {{ font-size: 11pt; font-weight: 600; }}
    #Muted {{ color: {c['ink_secondary']}; }}
    #Hint {{ color: {c['ink_muted']}; font-size: 9pt; }}

    /* Cards */
    #Card {{
        background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 12px;
    }}
    #StatCard {{
        background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 12px;
    }}
    #StatLabel {{ color: {c['ink_secondary']}; font-size: 9pt; font-weight: 600; }}
    #StatValue {{ font-size: 21pt; font-weight: 600; color: {c['ink']}; }}
    #StatValueEmpty {{ font-size: 15pt; font-weight: 500; color: {c['ink_muted']}; }}
    #StatDetail {{ color: {c['ink_secondary']}; font-size: 8.5pt; }}
    #InsightCard {{
        background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px;
    }}
    #InsightTitle {{ font-weight: 600; font-size: 10.5pt; }}

    #Banner {{
        background: {c['warning_soft']}; border: 1px solid {c['warning_border']}; border-radius: 10px;
    }}
    #EmptyState {{
        background: {c['surface']}; border: 1px dashed {c['border_strong']}; border-radius: 14px;
    }}
    #EmptyTitle {{ font-size: 16pt; font-weight: 600; }}

    /* Buttons */
    QPushButton {{
        background: {c['surface']}; border: 1px solid {c['border_strong']}; border-radius: 8px;
        padding: 7px 14px; font-weight: 500;
    }}
    QPushButton:hover {{ background: {c['primary_soft']}; border-color: {c['primary']}; }}
    QPushButton:pressed {{ background: #D5E9DD; }}
    QPushButton:disabled {{ color: {c['ink_muted']}; background: #F1F3F1; border-color: {c['border']}; }}
    QPushButton#Primary {{
        background: {c['primary']}; color: #FFFFFF; border: 1px solid {c['primary']}; font-weight: 600;
    }}
    QPushButton#Primary:hover {{ background: {c['primary_hover']}; }}
    QPushButton#Primary:pressed {{ background: {c['primary_pressed']}; }}
    QPushButton#Primary:disabled {{ background: #9DBFAC; border-color: #9DBFAC; color: #F4F8F5; }}
    QPushButton#Danger {{ color: {c['danger']}; border-color: #E3B5B0; }}
    QPushButton#Danger:hover {{ background: {c['danger_soft']}; border-color: {c['danger']}; }}
    QPushButton#Link {{
        background: transparent; border: none; color: {c['primary']}; padding: 4px 6px; font-weight: 600;
    }}
    QPushButton#Link:hover {{ text-decoration: underline; }}
    QPushButton#SidebarAction {{
        background: {c['accent']}; color: #1C2B22; border: none; font-weight: 600; padding: 9px 14px;
    }}
    QPushButton#SidebarAction:hover {{ background: #D9B43A; }}

    /* Inputs */
    QLineEdit, QComboBox, QDateEdit, QSpinBox, QPlainTextEdit, QTextEdit {{
        background: {c['surface']}; border: 1px solid {c['border_strong']}; border-radius: 7px;
        padding: 5px 8px; selection-background-color: {c['primary']};
    }}
    QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QPlainTextEdit:focus, QSpinBox:focus {{
        border: 1px solid {c['primary']};
    }}
    QComboBox::drop-down, QDateEdit::drop-down {{ border: none; width: 22px; }}
    QComboBox QAbstractItemView {{
        background: {c['surface']}; border: 1px solid {c['border_strong']};
        selection-background-color: {c['primary_soft']}; selection-color: {c['ink']};
    }}
    QCheckBox {{ spacing: 6px; }}

    /* Tables */
    QTableView, QTableWidget, QTreeWidget {{
        background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px;
        gridline-color: #EEF1EE; alternate-background-color: #F8FAF8;
        selection-background-color: {c['primary_soft']}; selection-color: {c['ink']};
    }}
    QHeaderView::section {{
        background: #F6F8F6; color: {c['ink_secondary']}; font-weight: 600; font-size: 9pt;
        border: none; border-bottom: 1px solid {c['border']}; padding: 7px 8px;
    }}
    QHeaderView {{ background: #F6F8F6; border: none; }}
    QHeaderView::section:vertical {{
        border-bottom: 1px solid #EEF1EE; border-right: 1px solid {c['border']}; padding: 0 10px;
    }}
    QTableCornerButton::section {{ background: #F6F8F6; border: none; }}

    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: #C9D3CC; border-radius: 4px; min-height: 30px; }}
    QScrollBar::handle:vertical:hover {{ background: #A9B7AE; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: #C9D3CC; border-radius: 4px; min-width: 30px; }}

    QDialog {{ background: {c['page']}; }}
    QMessageBox {{ background: {c['surface']}; }}
    """
