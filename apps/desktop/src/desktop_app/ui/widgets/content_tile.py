from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QPushButton, QSizePolicy, QWidget

from desktop_app.i18n import tr
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp


class ContentTile(QPushButton):
    """Coloured tile for one kind of game content: title plus how many saved teams it holds."""

    def __init__(self, title: str, colour: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._title = title
        self._colour = QColor(colour)
        self.count = 0
        self.setCheckable(True)
        self.setProperty("glowColor", self._colour.lighter(150).name())
        # The app style sheet sets a min-height for buttons, which would win over setFixedHeight.
        self.setStyleSheet(f"min-height: {dp(66)}px; max-height: {dp(66)}px; padding: 0;")
        self.setMinimumWidth(dp(104))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setToolTip(title)
        self.set_count(0)

    def set_count(self, count: int) -> None:
        self.count = int(count)
        self.setAccessibleName(f"{self._title}, {self._count_text()}")
        self.update()

    def _count_text(self) -> str:
        if self.count == 0:
            return tr("off.teams_none")
        return tr("off.teams_one") if self.count == 1 else tr("off.teams", n=self.count)

    def paintEvent(self, _event) -> None:  # noqa: N802
        accent = QColor(_theme.C["accent"])
        on = self.isChecked()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        path = QPainterPath()
        path.addRoundedRect(rect, dp(10), dp(10))
        lit = on or self.underMouse()
        fill = QLinearGradient(rect.topLeft(), rect.bottomRight())
        fill.setColorAt(0, self._colour.lighter(118) if lit else self._colour)
        fill.setColorAt(1, self._colour if on else self._colour.darker(260))
        p.fillPath(path, fill)

        text = rect.adjusted(dp(12), dp(12), -dp(8), 0)
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(dp(17))
        title = QFontMetrics(font).elidedText(self._title, Qt.ElideRight, int(text.width()))
        p.setFont(font)
        p.setPen(QColor(0, 0, 0, 170))
        p.drawText(text.translated(1.5, 1.5), Qt.AlignLeft | Qt.AlignTop, title)
        p.setPen(QColor("white"))
        p.drawText(text, Qt.AlignLeft | Qt.AlignTop, title)
        font.setBold(False)
        font.setPixelSize(dp(13))
        p.setFont(font)
        p.setPen(QColor(255, 255, 255, 215))
        p.drawText(text.translated(0, dp(25)), Qt.AlignLeft | Qt.AlignTop, self._count_text())

        if on or self.hasFocus():
            p.setPen(QPen(accent, 2.2 if on else 1.4))
        else:
            p.setPen(QPen(QColor(_theme.C["border"]), 1))
        p.drawPath(path)
        p.end()
