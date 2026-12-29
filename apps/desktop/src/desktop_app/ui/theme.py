from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from desktop_app.ui.dpi import dp

# The one look of the app ("Midnight")
C: dict[str, str] = dict(
    # backgrounds: deep navy; cards clearly lift off the page, inputs sink below it
    bg="#11161b", bg_mid="#1a2229", bg_card="#202a33", bg_input="#10151a",
    # borders
    border="#34424c", border_hover="#65cabc",
    # text
    text="#f1f5f6", text_dim="#a4b3bd", text_disabled="#697781",
    # accents
    accent="#76d4c3", accent_bg="#22685f", accent_hover="#28756a", accent_pressed="#1b544d",
    highlight_bg="#284b46",
    # semantic
    green="#2fd27f", red="#ff5c6c", orange="#ffb020", purple="#a879ff",
    # tabs
    tab_pane="#151c22", tab_border="#303b44",
    tab_text="#a4b3bd", tab_active_text="#f1f5f6", tab_hover_text="#e0e8ec",
    tab_accent="#76d4c3",
    # progress
    progress_chunk="background-color: #76d4c3",
    # scrollbar
    scrollbar_handle="#3d4d59",
    # cards
    card_bg="#202a33", card_border="#34424c",
    # elements
    elem_fire="#ff5c6c", elem_water="#45a8ff", elem_wind="#ffd23f",
    elem_light="#f4f6fb", elem_dark="#a879ff",
    # settings frame
    settings_bg="#1a2229",
    # tooltip
    tooltip_bg="#10151a", tooltip_border="#34424c",
    # popup
    popup_bg="#10151a", popup_border="#34424c",
    # stat key color in monster cards
    stat_key_color="#e8c252",
    stat_val_color="#ddd",
    stat_bonus_color="#6dcc5a",
    stat_ls_color="#ffcc66",
)


def apply_dark_palette(app: QApplication) -> None:
    """Apply the palette + global stylesheet."""
    app.setStyle("Fusion")
    c = C  # shorthand
    font = app.font()
    font.setFamily("Segoe UI")
    font.setPointSizeF(max(12.0, font.pointSizeF()))
    app.setFont(font)

    p = QPalette()
    p.setColor(QPalette.Window, QColor(c["bg"]))
    p.setColor(QPalette.WindowText, QColor(c["text"]))
    p.setColor(QPalette.Base, QColor(c["bg_card"]))
    p.setColor(QPalette.AlternateBase, QColor(c["bg_mid"]))
    _tooltip_text = "#e6edf3"
    p.setColor(QPalette.ToolTipBase, QColor(c["tooltip_bg"]))
    p.setColor(QPalette.ToolTipText, QColor(_tooltip_text))
    p.setColor(QPalette.Text, QColor(c["text"]))
    p.setColor(QPalette.Button, QColor(c["bg_card"]))
    p.setColor(QPalette.ButtonText, QColor(c["text"]))
    p.setColor(QPalette.BrightText, QColor("#ffffff"))
    p.setColor(QPalette.Link, QColor(c["accent"]))
    p.setColor(QPalette.Highlight, QColor(c["highlight_bg"]))
    p.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    p.setColor(QPalette.Disabled, QPalette.Text, QColor(c["text_disabled"]))
    p.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(c["text_disabled"]))
    app.setPalette(p)

    app.setStyleSheet(f"""
        * {{ font-family: "Segoe UI"; }}
        /* A Windows theme event resets item views to the small system font; a style sheet font stays. */
        QAbstractItemView {{ font-size: {font.pointSizeF():g}pt; }}

        QToolTip {{ color: {_tooltip_text}; background: {c['tooltip_bg']}; border: 1px solid {c['tooltip_border']}; border-radius: {dp(8)}px; padding: {dp(6)}px {dp(10)}px; }}

        QPushButton {{
            background-color: {c['bg_card']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: {dp(8)}px;
            padding: {dp(6)}px {dp(14)}px; min-height: {dp(28)}px;
            font-weight: 500;
        }}
        QPushButton:hover {{ background-color: {c['bg_mid']}; border-color: {c['border_hover']}; color: {c['text']}; }}
        QPushButton:pressed {{ background-color: {c['bg']}; border-color: {c['accent']}; }}
        QPushButton:focus {{
            border-color: {c['border_hover']};
            outline: none;
        }}
        QPushButton:default, QPushButton:auto-default {{
            outline: none;
        }}
        QPushButton:disabled {{ color: {c['text_disabled']}; border-color: {c['border']}; }}
        QPushButton[danger="true"] {{
            background-color: transparent;
            color: {c['red']};
            border-color: {c['red']};
        }}
        QPushButton[danger="true"]:hover {{
            background-color: {c['red']};
            color: #ffffff;
        }}
        QPushButton[ghost="true"] {{
            background-color: transparent;
        }}
        QPushButton[chip="true"] {{
            background-color: transparent; color: {c['text_dim']};
            border: 1px solid {c['border']}; border-radius: {dp(14)}px;
            padding: {dp(3)}px {dp(12)}px; min-height: {dp(22)}px; font-weight: 600;
        }}
        QPushButton[chip="true"]:hover {{ background-color: {c['bg_mid']}; color: {c['text']}; border-color: {c['border_hover']}; }}
        QPushButton[chip="true"]:checked {{ background-color: {c['highlight_bg']}; color: {c['accent']}; border-color: {c['accent']}; }}
        QPushButton[primary="true"] {{ background-color: {c['accent_bg']}; color: #ffffff; font-weight: 700; border: 1px solid {c['accent_hover']}; }}
        QPushButton[primary="true"]:hover {{ background-color: {c['accent_hover']}; }}
        QPushButton[primary="true"]:pressed {{ background-color: {c['accent_pressed']}; }}
        QPushButton[primary="true"]:disabled {{ background-color: {c['bg_input']}; color: {c['text_disabled']}; border-color: {c['border']}; }}

        QLineEdit, QComboBox {{
            background-color: {c['bg_input']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: {dp(8)}px;
            padding: {dp(6)}px {dp(10)}px;
            min-height: {dp(28)}px;
        }}
        QSpinBox {{
            background-color: {c['bg_input']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: {dp(8)}px;
            padding: {dp(5)}px {dp(10)}px;
            min-height: {dp(28)}px;
        }}
        QLineEdit::placeholder {{ color: {c['text_dim']}; }}
        QLineEdit:focus, QSpinBox:focus {{
            border-color: {c['accent']};
            outline: 1px solid {c['accent']};
            outline-offset: 0px;
        }}
        QComboBox:focus {{ border-color: {c['accent']}; }}
        QComboBox QAbstractItemView {{
            background-color: {c['bg_card']}; color: {c['text']};
            selection-background-color: {c['highlight_bg']};
            border: 1px solid {c['border']};
            border-radius: {dp(8)}px;
            outline: none;
        }}
        QComboBox::drop-down {{ border: none; }}
        QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{ width: {dp(18)}px; border: none; }}

        QDialog {{ background-color: {c['bg']}; color: {c['text']}; }}
        QMessageBox {{ background-color: {c['bg']}; color: {c['text']}; }}
        QLabel {{ color: {c['text']}; }}
        QLabel[status="muted"] {{ color: {c['text_dim']}; font-size: 11pt; }}
        QLabel[status="success"] {{ color: {c['green']}; font-weight: 600; }}
        QLabel[status="error"] {{ color: {c['red']}; font-weight: 600; }}

        QGroupBox {{
            color: {c['text_dim']}; border: 1px solid {c['border']};
            border-radius: {dp(10)}px; margin-top: {dp(10)}px; padding-top: {dp(16)}px;
        }}
        QGroupBox::title {{ subcontrol-origin: margin; left: {dp(10)}px; padding: 0 {dp(6)}px; color: {c['text_dim']}; }}
        QFrame#OptSettings {{
            background: {c['settings_bg']};
            border: 1px solid {c['border']};
            border-radius: {dp(10)}px;
        }}

        QTabWidget::pane {{ border: 1px solid {c['tab_border']}; }}
        QTabBar::tab {{
            background-color: transparent; color: {c['tab_text']};
            border: 1px solid transparent; border-radius: {dp(8)}px;
            padding: {dp(8)}px {dp(14)}px;
        }}
        QTabBar::tab:selected {{
            background-color: {c['bg_mid']}; color: {c['tab_active_text']};
            border-color: {c['tab_border']}; border-bottom: 2px solid {c['tab_accent']}; font-weight: bold;
        }}
        QTabBar::tab:hover {{ color: {c['tab_hover_text']}; border-color: {c['tab_border']}; }}

        QTableWidget, QTableView {{
            background-color: {c['bg_mid']}; alternate-background-color: {c['bg']};
            color: {c['text']}; gridline-color: {c['border']};
            border: 1px solid {c['border']}; border-radius: {dp(10)}px;
            selection-background-color: {c['highlight_bg']}; selection-color: #ffffff;
        }}
        QTableWidget::item, QTableView::item {{ padding: {dp(8)}px {dp(10)}px; border: none; }}
        QTableWidget::item:selected, QTableView::item:selected {{
            background-color: {c['highlight_bg']};
            border-left: 2px solid {c['accent']};
        }}
        QHeaderView {{ background-color: {c['bg']}; }}
        QHeaderView::section {{
            background-color: {c['bg']}; color: {c['text_dim']};
            border: none; border-bottom: 1px solid {c['border']}; border-right: 1px solid {c['bg']};
            padding: {dp(8)}px {dp(10)}px;
            font-weight: 600;
        }}

        QScrollBar:vertical {{ background: transparent; width: {dp(8)}px; margin: 0; }}
        QScrollBar::handle:vertical {{
            background: {c['scrollbar_handle']}; border-radius: {dp(4)}px;
            min-height: {dp(24)}px; margin: {dp(2)}px;
        }}
        QScrollBar::handle:vertical:hover {{ background: {c['accent']}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar:horizontal {{ background: transparent; height: {dp(8)}px; margin: 0; }}
        QScrollBar::handle:horizontal {{
            background: {c['scrollbar_handle']}; border-radius: {dp(4)}px;
            min-width: {dp(24)}px; margin: {dp(2)}px;
        }}
        QScrollBar::handle:horizontal:hover {{ background: {c['accent']}; }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

        QProgressDialog {{ background-color: {c['bg']}; color: {c['text']}; }}
        QProgressBar {{
            background-color: {c['bg_input']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: {dp(4)}px; text-align: center;
        }}
        QProgressBar::chunk {{ {c['progress_chunk']}; border-radius: {dp(4)}px; }}

        QListWidget, QListView {{
            background-color: {c['bg_mid']}; alternate-background-color: {c['bg']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: {dp(10)}px;
            outline: none;
        }}
        QListWidget::item, QListView::item {{
            padding: {dp(7)}px {dp(10)}px;
            border-radius: {dp(6)}px;
            margin: {dp(1)}px {dp(4)}px;
        }}
        QListWidget::item:hover, QListView::item:hover {{ background-color: {c['bg_card']}; }}
        QListWidget::item:selected, QListView::item:selected {{
            background-color: {c['highlight_bg']};
            color: #ffffff;
        }}
        QScrollArea {{ background-color: {c['bg']}; border: none; }}

        QMenu {{ background-color: {c['bg_card']}; color: {c['text']}; border: 1px solid {c['border']}; border-radius: {dp(6)}px; }}
        QMenu::item:selected {{ background-color: {c['highlight_bg']}; }}

        QStatusBar {{
            background-color: {c['bg']};
            color: {c['text_dim']};
            border-top: 1px solid {c['border']};
        }}
        QMenuBar {{ background-color: {c['bg']}; color: {c['text']}; }}
        QMenuBar::item:selected {{ background-color: {c['highlight_bg']}; }}

        QCheckBox {{ color: {c['text']}; spacing: {dp(6)}px; }}
        QCheckBox::indicator {{
            width: {dp(16)}px; height: {dp(16)}px;
            border: 1px solid {c['border']}; border-radius: {dp(4)}px;
            background: {c['bg_input']};
        }}
        QCheckBox::indicator:checked {{
            background: {c['accent']}; border-color: {c['accent']};
            image: url("data:image/svg+xml,<svg/>"); /* forces repaint */
        }}
        QCheckBox::indicator:hover {{ border-color: {c['accent']}; background: {c['accent_hover']}; }}
        QCheckBox:focus {{ outline: none; }}
        QCheckBox::indicator:focus {{ border-color: {c['accent']}; }}

        QSplitter::handle {{ background: {c['bg_mid']}; }}
        QSplitter::handle:horizontal {{ width: 1px; }}
        QSplitter::handle:vertical {{ height: 1px; }}
    """)
