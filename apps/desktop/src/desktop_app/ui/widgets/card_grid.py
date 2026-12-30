"""Card grid for rune/artifact inventories: a virtualised QListView plus shared card painting."""
from __future__ import annotations

from typing import Any, Callable, List, Sequence, Tuple

from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QFrame, QHBoxLayout, QLineEdit, QListView, QPushButton, QStyle, QStyledItemDelegate,
    QVBoxLayout, QWidget,
)

from desktop_app.i18n import tr
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.widgets import chips

# Efficiency bar range in %: wide enough for 130%+ runes, tight enough that 90 vs 100 is visible.
EFF_BAR_MIN = 40.0
EFF_BAR_MAX = 130.0


def filter_bar(search_box: QLineEdit) -> tuple[QFrame, QHBoxLayout, chips.FlowLayout, QVBoxLayout]:
    """Search and result actions on top, below them the chip groups and what stands to their right."""
    c = _theme.C
    tile = "QFrame#inventoryFilterBar QPushButton[chip=\"true\"]"
    mode = "QFrame#inventoryFilterBar QFrame#filterModes"
    frame = QFrame()
    frame.setObjectName("inventoryFilterBar")
    frame.setStyleSheet(
        f"QFrame#inventoryFilterBar {{ background: {c['bg_mid']}; border-radius: {dp(12)}px; border: none; }}"
        f"QFrame#inventoryFilterBar QLabel {{ color: {c['text_dim']}; border: none; background: transparent; }}"
        f"{tile} {{ background: {c['bg_card']}; color: {c['text']}; border: 1px solid transparent;"
        f" border-radius: {dp(8)}px; padding: {dp(3)}px {dp(9)}px; min-height: {dp(26)}px; }}"
        f"{tile}[flat=\"true\"] {{ background: transparent; padding: 0; }}"
        f"{tile}:hover {{ border-color: {c['border_hover']}; }}"
        f"{tile}:checked {{ background: {c['highlight_bg']}; color: {c['accent']}; border-color: {c['accent']}; }}"
        f"{mode} {{ background: {c['bg_input']}; border: 1px solid {c['border']}; border-radius: {dp(10)}px; }}"
        f"{mode} QPushButton[chip=\"true\"] {{ background: transparent; color: {c['text_dim']}; border: none;"
        f" padding: {dp(3)}px {dp(16)}px; }}"
        f"{mode} QPushButton[chip=\"true\"]:hover {{ color: {c['text']}; }}"
        f"{mode} QPushButton[chip=\"true\"]:checked {{ background: {c['accent_bg']}; color: #ffffff; }}"
    )
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(dp(12), dp(10), dp(12), dp(12))
    layout.setSpacing(dp(10))
    search_row = QHBoxLayout()
    body = QHBoxLayout()
    groups = chips.FlowLayout(spacing=dp(20), line_spacing=dp(8))
    side = QVBoxLayout()
    side.setSpacing(0)
    body.addLayout(groups, 1)
    body.addLayout(side)
    layout.addLayout(search_row)
    layout.addLayout(body)
    search_box.setClearButtonEnabled(True)
    search_box.setMinimumWidth(dp(220))
    search_box.setMaximumWidth(dp(400))
    search_row.addWidget(search_box, 1)
    return frame, search_row, groups, side


def reset_button(row: QHBoxLayout | QVBoxLayout, on_reset: Callable) -> QPushButton:
    """Only shown while a filter is on, its place stays free."""
    button = chips.chip(row, on_toggle=on_reset, checkable=False)
    policy = button.sizePolicy()
    policy.setRetainSizeWhenHidden(True)
    button.setSizePolicy(policy)
    return button


# (i18n key of the sort entry, key function, descending unless the arrow turns it around)
SortEntry = Tuple[str, Callable[[Any], Any], bool]


def direction_button(row: QHBoxLayout, refresh: Callable) -> QPushButton:
    """The arrow beside the sort box; checked = the other way round than usual for the entry."""
    button = chips.chip(row, "", refresh)
    button.setFixedWidth(dp(34))
    return button


def sort_rows(rows: List[Any], sorts: Sequence[SortEntry], combo: QComboBox, button: QPushButton) -> str:
    """Sort in place as chosen, the most efficient first among equals; returns the key of the entry."""
    name, key, descending = sorts[max(0, combo.currentIndex())]
    descending ^= button.isChecked()
    button.setText("↓" if descending else "↑")
    button.setToolTip(tr("ui.sort_descending" if descending else "ui.sort_ascending"))
    rows.sort(key=lambda row: row.eff, reverse=True)
    rows.sort(key=key, reverse=descending)
    return name


def plan_colour() -> str:
    """The one colour for "still to do": planned gems, grinds and conversions and the efficiency they lead to."""
    return _theme.C["elem_water"]


class CardListModel(QAbstractListModel):
    """Rows are plain Python objects; the delegate reads them from Qt.UserRole."""

    def __init__(self, tooltip_fn: Callable[[Any], str] | None = None, parent=None):
        super().__init__(parent)
        self._rows: List[Any] = []
        self._tooltip_fn = tooltip_fn

    def set_rows(self, rows: List[Any]) -> None:
        self.beginResetModel()
        self._rows = list(rows)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        if role == Qt.UserRole:
            return row
        if role == Qt.ToolTipRole and self._tooltip_fn is not None:
            return self._tooltip_fn(row)  # built on hover only
        return None


class CardGridView(QListView):
    """Wrapping grid whose cards stretch so each row fills the width."""

    def __init__(self, min_card_width: int, card_height: int, parent: QWidget | None = None):
        super().__init__(parent)
        self._min_w = int(min_card_width)
        self._card_h = int(card_height)
        self.gap = dp(10)
        self.setViewMode(QListView.IconMode)
        self.setFlow(QListView.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListView.Adjust)
        self.setMovement(QListView.Static)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.NoSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.verticalScrollBar().setSingleStep(dp(28))
        self.setFrameShape(QFrame.NoFrame)
        self.setMouseTracking(True)
        self.viewport().setAttribute(Qt.WA_Hover, True)
        self.setStyleSheet("QListView { background: transparent; border: none; }")
        self._fit_grid()

    def card_size(self) -> QSize:
        g = self.gridSize()
        return QSize(g.width() - self.gap, g.height() - self.gap)

    def resizeEvent(self, event) -> None:  # noqa: N802
        self._fit_grid()
        super().resizeEvent(event)

    def _fit_grid(self) -> None:
        # The place of the scroll bar stays free: cards that grow when it goes no longer fit beside each other in
        # Qt's layout, the extra row brings it back, and so on forever.
        bar = self.style().pixelMetric(QStyle.PM_ScrollBarExtent, None, self.verticalScrollBar())
        avail = max(self._min_w, self.maximumViewportSize().width() - bar - dp(2))
        cols = max(1, avail // (self._min_w + self.gap))
        size = QSize(avail // cols, self._card_h + self.gap)
        if size != self.gridSize():
            self.setGridSize(size)


class CardStrip(CardGridView):
    """The cards of the inventory pages, as high as its rows: the sheet scrolls, not the grid."""

    _count = 0
    _columns: Tuple[int, ...] = (1,)

    def __init__(self, columns: Tuple[int, ...], min_card_width: int, card_height: int, tooltip_fn):
        super().__init__(min_card_width, card_height)
        self._columns = columns  # allowed columns, widest first
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        edge = -(self.gap // 2)  # the grid keeps half a gap beside the cards and a whole one below them
        self.setViewportMargins(edge, 0, edge, -self.gap)
        self._cards = CardListModel(tooltip_fn, self)
        self.setModel(self._cards)

    def set_rows(self, rows: List[Any]) -> None:
        self._count = len(rows)
        self._cards.set_rows(rows)
        self._fit_grid()

    def _fit_grid(self) -> None:
        avail = max(self._min_w, self.viewport().width() - dp(2))
        cols = next((n for n in self._columns if n * (self._min_w + self.gap) <= avail), 1)
        self.setGridSize(QSize(avail // cols, self._card_h + self.gap))
        self.setFixedHeight(max(0, -(-self._count // cols) * self.gridSize().height() - self.gap))

    def wheelEvent(self, event) -> None:  # noqa: N802
        event.ignore()


class CardDelegate(QStyledItemDelegate):
    """Base delegate: subclasses implement paint_card(painter, rect, row, hovered)."""

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        view = self.parent()
        return view.card_size() if isinstance(view, CardGridView) else QSize(dp(300), dp(200))

    def paint(self, painter: QPainter, option, index) -> None:
        row = index.data(Qt.UserRole)
        if row is None:
            return
        view = self.parent()
        size = view.card_size() if isinstance(view, CardGridView) else option.rect.size()
        rect = QRect(option.rect.topLeft(), size)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        try:
            self.paint_card(painter, rect, row, bool(option.state & QStyle.State_MouseOver), option.font)
        finally:
            painter.restore()

    def paint_card(self, p: QPainter, rect: QRect, row: Any, hovered: bool, base_font: QFont) -> None:
        raise NotImplementedError


# ── shared painting helpers ─────────────────────────────────────

def font(base: QFont, delta_pt: float = 0.0, bold: bool = False) -> QFont:
    f = QFont(base)
    if delta_pt:
        f.setPointSizeF(max(6.0, f.pointSizeF() + delta_pt))
    f.setBold(bold)
    return f


# From which efficiency on: green, accent, gold. Artifacts can't be ground, so good ones end at about 100.
RUNE_TIERS = (80.0, 100.0, 120.0)
ARTIFACT_TIERS = (70.0, 80.0, 90.0)


def eff_colour(value: float, tiers: Sequence[float] = RUNE_TIERS) -> QColor:
    return QColor(_theme.C[("text_dim", "green", "accent", "orange")[sum(value >= tier for tier in tiers)]])


def draw_card_frame(p: QPainter, rect: QRect, accent: QColor, hovered: bool) -> QRectF:
    """Rounded card with a quality-coloured stripe on the left; returns the content rect."""
    c = _theme.C
    r = QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5)
    radius = dp(10)
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    p.fillPath(path, QColor(c["bg_mid"] if hovered else c["card_bg"]))
    p.save()
    p.setClipPath(path)
    p.fillRect(QRectF(r.left(), r.top(), dp(4), r.height()), accent)
    p.restore()
    p.setPen(QPen(QColor(c["border_hover"] if hovered else c["card_border"]), 1))
    p.drawPath(path)
    pad = dp(12)
    return r.adjusted(pad + dp(4), pad, -pad, -pad)


def draw_portrait(p: QPainter, rect: QRectF, icon: QIcon) -> None:
    path = QPainterPath()
    path.addRoundedRect(rect, dp(5), dp(5))
    p.save()
    p.setClipPath(path)
    p.fillPath(path, QColor(_theme.C["bg_input"]))
    if not icon.isNull():
        p.drawPixmap(rect.toRect(), icon.pixmap(QSize(int(rect.width() * 2), int(rect.height() * 2))))
    p.restore()


def draw_wearer(p: QPainter, rect: QRectF, base: QFont, name: str, change: float | None, icon: QIcon | None) -> None:
    """Who wears the item, and the efficiency it gains over the one it replaces."""
    c = _theme.C
    if icon is not None:
        draw_portrait(p, QRectF(rect.left(), rect.top(), rect.height(), rect.height()), icon)
        rect = rect.adjusted(rect.height() + dp(8), 0, 0, 0)
    if change is not None:
        line = QRectF(rect.left(), rect.center().y(), rect.width(), rect.height() / 2)
        draw_text(p, line if icon is not None else rect, f"{'▲' if change >= 0 else '▼'} {abs(change):.1f}%", font(base, -1.5, True),
                  QColor(c["green"] if change >= 0 else c["red"]))
        rect = QRectF(rect.left(), rect.top(), rect.width(), rect.height() / 2)
    if icon is not None:
        draw_text(p, rect, name, font(base), QColor(c["text"]))


def draw_text(p: QPainter, rect: QRectF, text: str, f: QFont, colour: QColor,
              align=Qt.AlignLeft | Qt.AlignVCenter) -> float:
    """Draw elided single-line text; returns the drawn width."""
    p.setFont(f)
    p.setPen(colour)
    fm = QFontMetrics(f)
    shown = fm.elidedText(text, Qt.ElideRight, int(rect.width()))
    p.drawText(rect, int(align) | Qt.TextDontClip.value, shown)  # rows are lower than the font, keep the descenders
    return float(fm.horizontalAdvance(shown))


def draw_eff_bar(p: QPainter, rect: QRectF, current: float, reachable: float | None = None,
                 tiers: Sequence[float] = RUNE_TIERS) -> None:
    """Track + current efficiency; *reachable* (e.g. Legend max) shows as a faded extension."""
    c = _theme.C

    def x_for(v: float) -> float:
        frac = (v - EFF_BAR_MIN) / (EFF_BAR_MAX - EFF_BAR_MIN)
        return rect.left() + rect.width() * max(0.0, min(1.0, frac))

    radius = rect.height() / 2
    track = QPainterPath()
    track.addRoundedRect(rect, radius, radius)
    p.fillPath(track, QColor(c["bg_input"]))
    colour = eff_colour(current, tiers)
    p.save()
    p.setClipPath(track)
    if reachable is not None and reachable > current:
        ghost = QColor(colour)
        ghost.setAlpha(70)
        p.fillRect(QRectF(rect.left(), rect.top(), x_for(reachable) - rect.left(), rect.height()), ghost)
    p.fillRect(QRectF(rect.left(), rect.top(), x_for(current) - rect.left(), rect.height()), colour)
    p.restore()
