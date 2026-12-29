from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QRegion
from PySide6.QtWidgets import QBoxLayout, QFrame, QLabel, QSizePolicy, QVBoxLayout, QWidget

from desktop_app.i18n import tr
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.widgets.close_button import CloseButton, _mix
from desktop_app.ui.widgets.selection_combos import _UnitSearchComboBox

# Role on the shared unit-combo model holding the monster's element ("Fire", "Water", ...).
ELEMENT_ROLE = Qt.UserRole + 1
NAME_ROLE = Qt.UserRole + 2  # plain name, without element, level and speed
SPD_ROLE = Qt.UserRole + 3


def element_colour(element: str) -> QColor:
    c = _theme.C
    key = {"fire": "elem_fire", "water": "elem_water", "wind": "elem_wind",
           "light": "elem_light", "dark": "elem_dark"}.get(str(element or "").strip().lower())
    return QColor(c[key]) if key else QColor(c["border"])


class _Portrait(QWidget):
    """Rounded monster portrait with an element-coloured ring; '+' when the slot is empty."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._icon = QIcon()
        self._ring = QColor(_theme.C["border"])
        self._opacity = 1.0
        self.setCursor(Qt.PointingHandCursor)

    def set_unit(self, icon: QIcon, ring: QColor) -> None:
        self._icon = icon
        self._ring = ring
        self.update()

    def set_opacity(self, opacity: float) -> None:
        self._opacity = opacity
        self.update()

    def paintEvent(self, _event) -> None:
        c = _theme.C
        side = min(self.width(), self.height())
        rect = QRectF((self.width() - side) / 2 + 1, (self.height() - side) / 2 + 1, side - 2, side - 2)
        radius = side * 0.16
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(self._opacity)
        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)
        p.fillPath(path, QColor(c["bg_input"]))
        if not self._icon.isNull():
            p.save()
            p.setClipPath(path)
            p.drawPixmap(rect.toRect(), self._icon.pixmap(QSize(int(side * 2), int(side * 2))))
            p.restore()
            p.setPen(QPen(self._ring, max(2.0, side / 32)))
        else:
            p.setPen(QColor(c["text_dim"]))
            font = QFont(self.font())
            font.setPixelSize(max(12, int(side * 0.45)))
            p.setFont(font)
            p.drawText(rect, Qt.AlignCenter, "+")
            p.setPen(QPen(QColor(c["border"]), 1.5, Qt.DashLine))
        p.drawPath(path)
        p.end()

    def mousePressEvent(self, event) -> None:
        card = self.parent()
        if isinstance(card, UnitSlotCard):
            card.combo.setFocus()
            card.combo.showPopup()
        super().mousePressEvent(event)


def portrait_pixmap(icon: QIcon, ring: QColor, side: int) -> QPixmap:
    """The rounded portrait with its element ring as a picture, for lists and labels."""
    portrait = _Portrait()
    portrait.resize(side, side)
    portrait.set_unit(icon, ring)
    pix = QPixmap(side * 2, side * 2)
    pix.setDevicePixelRatio(2.0)
    pix.fill(Qt.transparent)
    portrait.render(pix, QPoint(), QRegion(), QWidget.DrawChildren)
    return pix


class UnitSlotCard(QFrame):
    """Builder slot: big portrait + the existing monster search combo.

    Horizontal cards let the portrait follow the card height. Vertical cards (def builder) are tinted in
    the element colour and stack portrait, name and speed; their × only shows while the mouse is over them.
    """

    def __init__(self, combo: _UnitSearchComboBox, vertical: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self.combo = combo
        self._vertical = bool(vertical)
        self._dimmed = False
        self.setObjectName("UnitSlotCard")
        self._portrait = _Portrait(self)
        combo.show_field_icon = False
        combo.set_unit_icon_size(QSize(dp(52), dp(52)))

        if self._vertical:
            lay = QVBoxLayout(self)
            lay.setContentsMargins(dp(6), dp(10), dp(6), dp(8))
            lay.setSpacing(dp(3))
            self._portrait.setFixedSize(dp(108), dp(108))
            lay.addWidget(self._portrait, 0, Qt.AlignHCenter)
            combo.field_role = NAME_ROLE
            combo.setMinimumWidth(dp(100))
            combo.lineEdit().setAlignment(Qt.AlignCenter)
            combo.lineEdit().setPlaceholderText(tr("builder.pick"))
            for popup in (combo.view(), combo.completer().popup()):  # wider than the slot: element, level, speed
                popup.setMinimumWidth(dp(340))
            lay.addWidget(combo)
            self.speed = QLabel()
            self.speed.setObjectName("UnitSlotSpeed")
            self.speed.setAlignment(Qt.AlignCenter)
            lay.addWidget(self.speed)
            self.clear_button = CloseButton(tr("tooltip.clear_slot"), 24, self)
            self.clear_button.hide()
            self.clear_button.clicked.connect(combo.clear_selection)
        else:
            combo.setMinimumWidth(dp(160))
            lay = QBoxLayout(QBoxLayout.LeftToRight, self)
            lay.setContentsMargins(dp(8), dp(6), dp(10), dp(6))
            lay.setSpacing(dp(12))
            lay.addWidget(self._portrait)
            lay.addWidget(combo, 1, Qt.AlignVCenter)
            self.setMinimumHeight(dp(60))
            self.setMaximumHeight(dp(132))
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        combo.field_synced.connect(self._sync)
        self._sync()

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        return hint if self._vertical else QSize(hint.width(), dp(84))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._vertical:
            self.clear_button.move(self.width() - self.clear_button.width() - dp(4), dp(4))
            return
        m = self.layout().contentsMargins()
        side = max(dp(40), self.height() - m.top() - m.bottom())
        if self._portrait.width() != side:
            self._portrait.setFixedSize(side, side)

    def enterEvent(self, event) -> None:  # noqa: N802
        super().enterEvent(event)
        if self._vertical:
            self.clear_button.setVisible(int(self.combo.currentData() or 0) > 0)

    def leaveEvent(self, event) -> None:  # noqa: N802
        super().leaveEvent(event)
        if self._vertical:
            self.clear_button.hide()

    def set_dimmed(self, dimmed: bool) -> None:
        if dimmed != self._dimmed:
            self._dimmed = dimmed
            self._portrait.set_opacity(0.4 if dimmed else 1.0)
            self._sync()

    def _sync(self, *_args) -> None:
        idx = self.combo.currentIndex()
        uid = int(self.combo.itemData(idx) or 0) if idx >= 0 else 0
        if uid <= 0:
            self._portrait.set_unit(QIcon(), QColor(_theme.C["border"]))
            accent = None
        else:
            accent = element_colour(str(self.combo.itemData(idx, ELEMENT_ROLE) or ""))
            self._portrait.set_unit(self.combo.itemIcon(idx), accent)
        if self._vertical:
            self.speed.setText(f"{int(self.combo.itemData(idx, SPD_ROLE) or 0)} SPD" if uid > 0 else "")
            if uid <= 0:
                self.clear_button.hide()
        style = self._style_for(accent)
        if style != self.styleSheet():  # restyling is slow, and a loaded builder syncs 30 slots
            self.setStyleSheet(style)

    def _style_for(self, accent: QColor | None) -> str:
        c = _theme.C
        if self._vertical:
            tint = _mix(QColor(c["card_bg"]), accent, 0.10 if self._dimmed else 0.26) if accent else QColor(c["card_bg"])
            text = c["text_disabled"] if self._dimmed else c["text"]
            speed = c["text_disabled"] if self._dimmed else c["accent"]
            return (
                f"QFrame#UnitSlotCard {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {tint.name()},"
                f" stop:1 {c['card_bg']}); border: none; border-radius: {dp(10)}px; }}"
                f"QLabel#UnitSlotSpeed {{ color: {speed}; font-size: 10.5pt; font-weight: 600; background: transparent; }}"
                f"QFrame#UnitSlotCard QComboBox {{ background: transparent; border: 1px solid transparent; color: {text};"
                f" font-size: 12pt; font-weight: 700; padding: 0; min-height: {dp(24)}px; border-radius: {dp(6)}px; }}"
                f"QFrame#UnitSlotCard QComboBox::drop-down {{ width: 0; border: none; }}"
                f"QFrame#UnitSlotCard QComboBox:hover, QFrame#UnitSlotCard QComboBox:focus {{"
                f" background: {c['bg_input']}; border-color: {c['border_hover']}; }}"
            )
        return (
            f"QFrame#UnitSlotCard {{ background: {c['card_bg']}; border: 1px solid {c['card_border']};"
            f" border-left: 3px solid {accent.name() if accent else c['card_border']}; border-radius: {dp(10)}px; }}"
            f"QFrame#UnitSlotCard QComboBox {{ background: transparent; border: 1px solid transparent;"
            f" font-size: 11pt; font-weight: 600; }}"
            f"QFrame#UnitSlotCard QComboBox:hover, QFrame#UnitSlotCard QComboBox:focus {{"
            f" background: {c['bg_input']}; border-color: {c['border']}; }}"
        )
