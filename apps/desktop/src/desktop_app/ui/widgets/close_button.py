"""The one × button for every clear/remove action: round, dim at rest, fades to red on hover."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QAbstractButton, QWidget

from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
        round(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


def _draw_x(p: QPainter, r: QRectF, colour: QColor, scale: float = 0.17) -> None:
    s = r.width() * scale
    c = r.center()
    p.setPen(QPen(colour, max(1.6, r.width() / 11), Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(c.x() - s, c.y() - s), QPointF(c.x() + s, c.y() + s))
    p.drawLine(QPointF(c.x() - s, c.y() + s), QPointF(c.x() + s, c.y() - s))


def close_icon(px: int = 16) -> QIcon:
    """Static × for places that need a QIcon (e.g. QLineEdit trailing actions)."""
    pix = QPixmap(px * 2, px * 2)
    pix.setDevicePixelRatio(2.0)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    _draw_x(p, QRectF(0, 0, px, px), QColor(_theme.C["text"]), scale=0.26)
    p.end()
    return QIcon(pix)


class CloseButton(QAbstractButton):
    def __init__(self, tooltip: str = "", size: int = 24, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(dp(size), dp(size))
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setToolTip(tooltip)
        self._t = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(140)
        self._anim.valueChanged.connect(self._tick)

    def _tick(self, v) -> None:
        self._t = float(v)
        self.update()

    def _fade(self, to: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(to)
        self._anim.start()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._fade(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._fade(0.0)
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        c = _theme.C
        red = QColor(c["red"])
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        fill = QColor(red)
        fill.setAlphaF(min(1.0, 0.16 * self._t + (0.22 if self.isDown() else 0.0)))
        p.setPen(QPen(_mix(QColor(c["border"]), red, self._t), 1))
        p.setBrush(fill)
        p.drawEllipse(r)
        _draw_x(p, r, _mix(QColor(c["text_dim"]), red.lighter(125), self._t))
        p.end()
