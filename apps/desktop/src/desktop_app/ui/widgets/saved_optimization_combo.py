from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QAbstractItemView, QStyle, QStyledItemDelegate, QStyleOptionComboBox

from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.widgets.card_grid import draw_card_frame, draw_text, font
from desktop_app.ui.widgets.selection_combos import _NoScrollComboBox


_TEAM_ROLE = Qt.UserRole + 1
_DATE_ROLE = Qt.UserRole + 2


class SavedOptimizationCombo(_NoScrollComboBox):
    """A compact picker that gives the team and its save time separate lines in the list."""

    def __init__(self) -> None:
        super().__init__()
        self.setMaximumWidth(dp(560))
        self.setMaxVisibleItems(6)
        self.setCursor(Qt.PointingHandCursor)
        self.setItemDelegate(_SavedOptimizationDelegate(self))
        view = self.view()
        view.setUniformItemSizes(True)
        view.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        c = _theme.C
        self.setStyleSheet(
            f"""
            QComboBox {{ combobox-popup: 0; padding-right: {dp(24)}px; }}
            QComboBox:enabled:hover {{ border-color: {c['border_hover']}; }}
            QComboBox:disabled {{ color: {c['text_disabled']}; }}
            QComboBox QAbstractItemView {{
                background: {c['popup_bg']}; border: 1px solid {c['popup_border']};
                border-radius: {dp(10)}px; padding: {dp(4)}px;
            }}
            """
        )
        self.currentTextChanged.connect(self.setToolTip)

    def add_optimization(self, team: str, saved_at: str, optimization_id: str) -> None:
        label = f"{team} – {saved_at}" if saved_at else team
        self.addItem(label, optimization_id)
        row = self.count() - 1
        self.setItemData(row, team, _TEAM_ROLE)
        self.setItemData(row, saved_at, _DATE_ROLE)
        self.setItemData(row, label, Qt.ToolTipRole)

    def initStyleOption(self, option: QStyleOptionComboBox) -> None:
        super().initStyleOption(option)
        # Leave space for the arrow and keep the full label available as a tooltip.
        field = self.style().subControlRect(QStyle.CC_ComboBox, option, QStyle.SC_ComboBoxEditField, self)
        option.currentText = option.fontMetrics.elidedText(option.currentText, Qt.ElideRight, field.width())


class _SavedOptimizationDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index) -> QSize:
        height = max(dp(56), option.fontMetrics.height() * 2 + dp(12))
        return QSize(0, height)

    def paint(self, painter, option, index) -> None:
        c = _theme.C
        current = index.row() == self.parent().currentIndex()
        highlighted = bool(option.state & (QStyle.State_Selected | QStyle.State_MouseOver))
        saved_at = index.data(_DATE_ROLE)
        rect = option.rect.adjusted(0, dp(2), 0, -dp(2))
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        body = draw_card_frame(painter, rect, QColor(c["accent"] if current else c["border"]), highlighted)
        body.setTop(rect.top() + dp(5))
        body.setBottom(rect.bottom() - dp(5))
        if current:
            check = QRectF(body.right() - dp(16), body.top(), dp(16), body.height())
            draw_text(painter, check, "✓", font(option.font, bold=True), QColor(c["accent"]))
            body.setRight(check.left() - dp(8))
        title = QRectF(body)
        if saved_at:
            title.setBottom(body.center().y())
            body.setTop(title.bottom())
            draw_text(painter, body, saved_at, font(option.font, -2), QColor(c["text_dim"]))
        draw_text(painter, title, index.data(_TEAM_ROLE) or "", font(option.font, bold=True), QColor(c["text"]))
        painter.restore()
