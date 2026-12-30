"""Toggle chips for filter bars (styled by the theme's QPushButton[chip="true"])."""
from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLayout, QPushButton, QVBoxLayout, QWidget

from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp


def chip(row: QLayout, text: str = "", on_toggle: Optional[Callable] = None, icon: QIcon | None = None,
         checkable: bool = True) -> QPushButton:
    btn = QPushButton(text)
    btn.setProperty("chip", True)
    btn.setCheckable(checkable)
    if icon is not None:
        btn.setIcon(icon)
    if on_toggle is not None:
        (btn.toggled if checkable else btn.clicked).connect(on_toggle)
    row.addWidget(btn)
    return btn


def group(row: QLayout, chips: QLayout | None = None) -> tuple[QLabel, QLayout]:
    """A caption with its chips below; returns the caption and the layout for the chips."""
    box = QWidget()
    column = QVBoxLayout(box)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(dp(4))
    caption = QLabel()
    caption.setStyleSheet(f"color: {_theme.C['text_dim']}; font-size: 9pt; font-weight: 700; letter-spacing: 1px;")
    column.addWidget(caption)
    if chips is None:
        chips = QHBoxLayout()
        chips.setSpacing(dp(4))
    column.addLayout(chips)
    row.addWidget(box)
    return caption, chips


def icon_chip(btn: QPushButton, label: str) -> None:
    """Show only the icon of a chip, its label as a tooltip."""
    btn.setText("")
    btn.setIconSize(QSize(dp(24), dp(24)))
    btn.setFixedWidth(dp(44))
    btn.setToolTip(label)
    btn.setAccessibleName(label)


def tint(btn: QPushButton, colour: str) -> None:
    """Text in *colour* while the chip is off."""
    btn.setStyleSheet(f"QPushButton {{ color: {colour}; }} QPushButton:checked {{ color: {_theme.C['accent']}; }}")


def dot_icon(colour: QColor, px: int = 10) -> QIcon:
    pix = QPixmap(px * 2, px * 2)
    pix.setDevicePixelRatio(2.0)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(colour)
    p.drawEllipse(QRectF(1, 1, px - 2, px - 2))
    p.end()
    return QIcon(pix)


def import_icon(colour: QColor, px: int = 20) -> QIcon:
    """An arrow down into a tray."""
    pix = QPixmap(px * 2, px * 2)
    pix.setDevicePixelRatio(2.0)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(px / 20, px / 20)
    p.setPen(QPen(colour, 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPolyline([QPointF(10, 2.5), QPointF(10, 12.5)])
    p.drawPolyline([QPointF(5.8, 8.5), QPointF(10, 12.7), QPointF(14.2, 8.5)])
    p.drawPolyline([QPointF(2.5, 12.5), QPointF(2.5, 17.5), QPointF(17.5, 17.5), QPointF(17.5, 12.5)])
    p.end()
    return QIcon(pix)


def checked(chips: dict) -> set:
    """Keys of the checked chips in a {key: QPushButton} group."""
    return {k for k, b in chips.items() if b.isChecked() and not b.isHidden()}


def uncheck_all(buttons) -> None:
    for btn in buttons:
        btn.blockSignals(True)
        btn.setChecked(False)
        btn.blockSignals(False)


class FlowLayout(QLayout):
    """Left-to-right layout that wraps into new lines (Qt's flow layout example), rows centred vertically."""

    def __init__(self, parent=None, spacing: int = 6, line_spacing: int | None = None):
        super().__init__(parent)
        self._line_spacing = spacing if line_spacing is None else line_spacing
        self._items = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(spacing)

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i):  # noqa: N802
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):  # noqa: N802
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._layout(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._layout(rect, apply=True)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _layout(self, rect: QRect, apply: bool) -> int:
        gap = self.spacing()
        lines, line, x = [], [], 0
        for item in self._items:
            if item.isEmpty():
                continue
            w = item.sizeHint().width()
            if line and x + w > rect.width():
                lines.append(line)
                line, x = [], 0
            line.append(item)
            x += w + gap
        if line:
            lines.append(line)
        y = rect.y()
        for line in lines:
            h = max(i.sizeHint().height() for i in line)
            if apply:
                x = rect.x()
                for item in line:
                    hint = item.sizeHint()
                    item.setGeometry(QRect(QPoint(x, y + (h - hint.height()) // 2), hint))
                    x += hint.width() + gap
            y += h + self._line_spacing
        return max(0, y - self._line_spacing - rect.y())
