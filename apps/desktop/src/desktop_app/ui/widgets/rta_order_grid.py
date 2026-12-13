from __future__ import annotations

from PySide6.QtCore import QItemSelectionModel, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QDrag, QPainter, QPen
from PySide6.QtWidgets import QListWidget, QStyle, QStyledItemDelegate

from desktop_app.ui import theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.widgets.card_grid import draw_card_frame, draw_portrait, draw_text, font


class _OrderCard(QStyledItemDelegate):
    def sizeHint(self, option, index):
        size = self.parent().gridSize()
        return size - QSize(dp(8), dp(8))

    def paint(self, painter, option, index):
        colours = theme.C
        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)
        accent = QColor(colours["accent"] if selected else colours["border"])
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        body = draw_card_frame(painter, option.rect, accent, selected or hovered)
        if selected:
            painter.setBrush(Qt.NoBrush)
            painter.setPen(accent)
            painter.drawRoundedRect(QRectF(option.rect).adjusted(1, 1, -1, -1), dp(10), dp(10))

        rank_size, portrait_size = dp(28), dp(50)
        rank = QRectF(body.left(), body.center().y() - rank_size / 2, rank_size, rank_size)
        portrait = QRectF(rank.right() + dp(8), body.center().y() - portrait_size / 2, portrait_size, portrait_size)
        painter.setBrush(QColor(colours["highlight_bg"]))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(rank)
        draw_text(painter, rank, str(index.row() + 1), font(option.font, bold=True), QColor(colours["accent"]), Qt.AlignCenter)
        icon = index.data(Qt.DecorationRole)
        if icon is not None:
            draw_portrait(painter, portrait, icon)

        name, _, level = str(index.data(Qt.DisplayRole) or "").partition(" | ")
        left = portrait.right() + dp(10)
        label = QRectF(left, body.top(), max(0, body.right() - left), body.height())
        if level:
            label.setHeight(body.height() / 2)
        draw_text(painter, label, name, font(option.font, bold=True), QColor(colours["text"]))
        if level:
            draw_text(painter, label.translated(0, label.height()), level, font(option.font, -1), QColor(colours["text_dim"]))
        painter.restore()


class RtaOrderGrid(QListWidget):
    """Keep row-major display order and the optimizer's list order in sync."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drop_row: int | None = None
        self.setViewMode(QListWidget.IconMode)
        self.setMovement(QListWidget.Static)
        self.setFlow(QListWidget.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListWidget.Adjust)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QListWidget.ExtendedSelection)
        self.setDragDropMode(QListWidget.InternalMove)
        # setMovement(Static) disables drops on the viewport, where drag events actually arrive.
        self.viewport().setAcceptDrops(True)
        self.setDropIndicatorShown(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.setMouseTracking(True)
        self.setItemDelegate(_OrderCard(self))
        self._fit_grid()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_grid()

    def _fit_grid(self):
        scroll_width = self.verticalScrollBar().sizeHint().width()
        width = max(dp(180), self.maximumViewportSize().width() - scroll_width - dp(2))
        columns = max(1, width // dp(270))
        self.setGridSize(QSize(width // columns, dp(88)))

    def startDrag(self, supported_actions):
        indexes = self.selectedIndexes()
        if not indexes:
            return
        anchor = self.currentIndex()
        if anchor not in indexes:
            anchor = indexes[0]
        drag = QDrag(self)
        drag.setMimeData(self.model().mimeData(indexes))
        rect = self.visualRect(anchor)
        drag.setPixmap(self.viewport().grab(rect))
        drag.setHotSpot(rect.center() - rect.topLeft())
        drag.exec(Qt.MoveAction)
        drag.deleteLater()
        self._clear_drop_indicator()

    def dragMoveEvent(self, event):
        super().dragMoveEvent(event)
        if event.source() is self:
            self._drop_row = self._insertion_row(event.position().toPoint())
            self.viewport().update()
            event.setDropAction(Qt.MoveAction)
            event.accept()

    def dragLeaveEvent(self, event):
        super().dragLeaveEvent(event)
        self._clear_drop_indicator()

    def dropEvent(self, event):
        self._clear_drop_indicator()
        if event.source() is not self:
            event.ignore()
            return
        self._move_selection(self._insertion_row(event.position().toPoint()))
        event.setDropAction(Qt.MoveAction)
        event.accept()

    def _insertion_row(self, point):
        for row in range(self.count()):
            rect = self.visualItemRect(self.item(row))
            if point.y() < rect.top() or (point.y() <= rect.bottom() and point.x() < rect.center().x()):
                return row
        return self.count()

    def _move_selection(self, destination: int) -> None:
        rows = sorted(index.row() for index in self.selectedIndexes())
        if not rows:
            return
        current = self.currentItem()
        items = [self.item(row) for row in rows]
        destination -= sum(row < destination for row in rows)
        if rows == list(range(destination, destination + len(rows))):
            return
        for row in reversed(rows):
            self.takeItem(row)
        for offset, item in enumerate(items):
            self.insertItem(destination + offset, item)
            item.setSelected(True)
        if current is not None:
            self.setCurrentItem(current, QItemSelectionModel.NoUpdate)
        self.viewport().update()

    def _clear_drop_indicator(self):
        self._drop_row = None
        self.viewport().update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._drop_row is None or not self.count():
            return
        at_end = self._drop_row == self.count()
        rect: QRect = self.visualItemRect(self.item(min(self._drop_row, self.count() - 1)))
        x = rect.right() + dp(3) if at_end else max(dp(1), rect.left() - dp(3))
        painter = QPainter(self.viewport())
        painter.setPen(QPen(QColor(theme.C["accent"]), dp(3), Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(x, rect.top() + dp(4), x, rect.bottom() - dp(4))
