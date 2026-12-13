"""App-wide hover micro-animations.

Every QPushButton and every widget with the dynamic property ``hoverCard`` gets a soft accent glow
that fades in on hover and dips on press. The effect only exists while it is visible, so idle
widgets render exactly as before. Widgets that bring their own graphics effect are left alone.
"""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QGraphicsDropShadowEffect, QPushButton, QWidget
from shiboken6 import isValid

from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp

_OURS = "_swtoGlow"


def _ancestor_has_effect(w: QWidget) -> bool:
    p = w.parentWidget()
    while p is not None:
        if p.graphicsEffect() is not None:
            return True
        p = p.parentWidget()
    return False


def _drop_if_idle(w: QWidget, eff: QGraphicsDropShadowEffect) -> None:
    if isValid(w) and isValid(eff) and w.graphicsEffect() is eff and eff.blurRadius() < 0.5:
        w.setGraphicsEffect(None)


def _glow(w: QWidget, blur: float, colour: QColor | None = None) -> None:
    eff = w.graphicsEffect()
    if eff is None:
        if blur <= 0 or _ancestor_has_effect(w):
            return
        eff = QGraphicsDropShadowEffect(w)
        eff.setProperty(_OURS, True)
        eff.setOffset(0, 0)
        eff.setBlurRadius(0)
        anim = QPropertyAnimation(eff, b"blurRadius", eff)
        anim.setDuration(150)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.finished.connect(lambda w=w, e=eff: QTimer.singleShot(0, lambda: _drop_if_idle(w, e)))
        w.setGraphicsEffect(eff)
    elif not eff.property(_OURS):
        return
    if colour is not None:
        eff.setColor(colour)
    anim = eff.findChild(QPropertyAnimation)
    anim.stop()
    anim.setStartValue(eff.blurRadius())
    anim.setEndValue(float(blur))
    anim.start()


def _colour(w: QWidget) -> QColor:
    c = _theme.C
    col = QColor(w.property("glowColor") or (c["red"] if w.property("danger") else c["accent"]))
    col.setAlpha(110 if isinstance(w, QPushButton) else 90)
    return col


class _HoverMotion(QObject):
    def eventFilter(self, obj, ev):  # noqa: N802
        t = ev.type()
        if t not in (QEvent.Enter, QEvent.Leave, QEvent.MouseButtonPress, QEvent.MouseButtonRelease):
            return False
        if not isinstance(obj, QWidget):
            return False
        is_btn = isinstance(obj, QPushButton)
        if not (is_btn or obj.property("hoverCard")):
            return False
        rest = dp(12) if is_btn else dp(20)
        if t == QEvent.Enter and obj.isEnabled():
            if is_btn and not obj.testAttribute(Qt.WA_SetCursor):
                obj.setCursor(Qt.PointingHandCursor)
            _glow(obj, rest, _colour(obj))
        elif t == QEvent.Leave:
            _glow(obj, 0)
        elif is_btn and obj.isEnabled():
            _glow(obj, dp(4) if t == QEvent.MouseButtonPress else rest)
        return False


_filter: _HoverMotion | None = None


def install(app: QApplication) -> None:
    global _filter
    if _filter is None:
        _filter = _HoverMotion(app)
        app.installEventFilter(_filter)
