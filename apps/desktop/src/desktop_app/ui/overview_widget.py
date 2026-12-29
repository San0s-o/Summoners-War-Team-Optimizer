"""Start page: the account at a glance, rune sets, and how good runes and artifacts are."""
from __future__ import annotations

from collections import Counter
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from PySide6.QtCore import QEvent, QMargins, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QStackedLayout, QToolTip, QVBoxLayout, QWidget,
)
from PySide6.QtCharts import QAreaSeries, QChart, QChartView, QLineSeries, QValueAxis

from desktop_app.domain.models import AccountData
from desktop_app.domain.presets import SET_NAMES, EFFECT_ID_TO_MAINSTAT_KEY
from desktop_app.engine.efficiency import rune_efficiency_max
from desktop_app.i18n import get_language, tr
from desktop_app.services.overview_analytics import ranked_artifact_items, ranked_rune_items
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.siege_cards_widget import (
    _ASSETS, _artifact_rich_tooltip, _rune_rich_tooltip, _rune_set_icon_cached, _rune_stat_parts, rune_icon,
)
from desktop_app.ui.widgets.card_grid import ARTIFACT_TIERS, RUNE_TIERS, eff_colour
from desktop_app.ui.widgets.unit_build_editor_widget import SegmentedChoice
from desktop_app.ui.widgets.unit_slot_card import element_colour

Ranked = List[Tuple[float, Any]]  # (efficiency, rune or artifact), best first
_ELEMENTS = {2: "fire", 1: "water", 3: "wind", 4: "light", 5: "dark"}  # unit attribute codes, in display order
_CURRENT, _HERO, _LEGEND, _ATTRIBUTE, _TYPE = "#ffb020", "#4aa3ff", "#2fd27f", "#76d4c3", "#a879ff"


def _number(n: int) -> str:
    return f"{n:,}" if get_language() == "en" else f"{n:,}".replace(",", ".")


def _average(ranked: Ranked) -> float:
    return sum(eff for eff, _item in ranked) / len(ranked) if ranked else 0.0


def _label(style: str = "", align=Qt.AlignLeft | Qt.AlignVCenter) -> QLabel:
    label = QLabel()
    label.setStyleSheet(style)
    label.setAlignment(align)
    return label


class _Card(QFrame):
    def __init__(self):
        super().__init__()
        c = _theme.C
        self.setObjectName("overviewCard")
        self.setStyleSheet(
            f"QFrame#overviewCard {{ background: {c['bg_mid']}; border: 1px solid {c['border']}; border-radius: {dp(13)}px; }}"
            "QLabel, QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }"
        )


# ------------------------------------------------------------
# Figures at the top
# ------------------------------------------------------------
class _ShareBar(QWidget):
    """One bar split into coloured shares; the share under the mouse names itself."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(dp(10))
        self._parts: List[Tuple[QColor, int, str]] = []

    def set_parts(self, parts: List[Tuple[QColor, int, str]]) -> None:
        self._parts = [part for part in parts if part[1]]
        self.update()

    def _rects(self):
        total = sum(n for _colour, n, _name in self._parts)
        x = 0.0
        for colour, n, name in self._parts:
            w = self.width() * n / total
            yield QRectF(x, 0, w, self.height()), colour, f"{name}: <b>{_number(n)}</b> ({100 * n / total:.0f}%)"
            x += w

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.ToolTip:
            text = next((text for rect, _colour, text in self._rects() if rect.contains(QPointF(event.pos()))), "")
            QToolTip.showText(event.globalPos(), text, self)
            return True
        return super().event(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), self.height() / 2, self.height() / 2)
        p.setClipPath(clip)
        p.fillRect(self.rect(), QColor(_theme.C["bg_input"]))
        for rect, colour, _text in self._rects():
            p.fillRect(rect.adjusted(0, 0, -dp(2), 0), colour)


class _FactCard(QFrame):
    """A name and a big figure on the left, a second figure on the right, their shares as a bar below."""

    def __init__(self):
        super().__init__()
        c = _theme.C
        self.setObjectName("factCard")
        self.setProperty("hoverCard", True)
        self.setStyleSheet(
            f"QFrame#factCard {{ background: {c['card_bg']}; border: 1px solid {c['card_border']}; border-radius: {dp(12)}px; }}"
            "QLabel { background: transparent; border: none; }"
        )
        grid = QGridLayout(self)
        grid.setContentsMargins(dp(14), dp(10), dp(14), dp(12))
        grid.setHorizontalSpacing(dp(10))
        grid.setVerticalSpacing(dp(2))
        grid.setColumnStretch(1, 1)
        dim, right = f"color: {c['text_dim']}; font-size: 11pt;", Qt.AlignRight | Qt.AlignVCenter
        self.icon = QLabel()
        self.icon.hide()
        self.name, self.value = _label(dim), _label()
        self.side_name, self.side_value = _label(dim, right), _label("", right)
        self.bar = _ShareBar()
        self.note = _label(dim)
        self.note.hide()
        grid.addWidget(self.icon, 0, 0, 3, 1)
        grid.addWidget(self.name, 0, 1)
        grid.addWidget(self.side_name, 0, 2)
        grid.addWidget(self.value, 1, 1)
        grid.addWidget(self.side_value, 1, 2)
        grid.addWidget(self.bar, 2, 1, 1, 2)
        grid.addWidget(self.note, 2, 1, 1, 2)
        grid.setRowMinimumHeight(2, dp(20))

    def show_figures(self, name: str, value: str, side_name: str, side_value: str, colour: QColor | None = None) -> None:
        self.name.setText(name)
        self.value.setText(value)
        self.side_name.setText(side_name)
        self.side_value.setText(side_value)
        self.value.setStyleSheet("font-size: 19pt; font-weight: 700;")
        self.side_value.setStyleSheet(
            f"font-size: 19pt; font-weight: 700; color: {(colour or QColor(_theme.C['text'])).name()};")

    def show_quality(self, name: str, ranked: Ranked, count: int, tiers: Sequence[float]) -> None:
        """How many there are, their average efficiency and how many reach each colour tier."""
        average = _average(ranked)
        self.show_figures(name, _number(count), tr("card.eff_average"), f"{average:.1f}%" if ranked else "–",
                          eff_colour(average, tiers))
        counts = Counter(sum(eff >= tier for tier in tiers) for eff, _item in ranked)
        low, mid, high = (f"{tier:.0f}" for tier in tiers)
        names = (f"{high}%+", f"{mid}–{high}%", f"{low}–{mid}%", f"&lt; {low}%")
        steps = (tiers[2], tiers[1], tiers[0], 0.0)
        self.bar.set_parts([(eff_colour(step, tiers), counts[3 - i], names[i]) for i, step in enumerate(steps)])

    def show_best(self, ranked: Ranked) -> None:
        for widget, visible in ((self.icon, True), (self.note, True), (self.bar, False)):
            widget.setVisible(visible and bool(ranked))
        if not ranked:
            self.show_figures(tr("overview.best_rune"), "–", "", "")
            self.setToolTip("")
            return
        eff, rune = ranked[0]
        self.show_figures(tr("overview.best_rune"), SET_NAMES.get(int(rune.set_id or 0), "?"),
                          f"{tr('ui.slot')} {int(rune.slot_no or 0)}", f"{eff:.1f}%", eff_colour(eff))
        self.icon.setPixmap(rune_icon(rune).pixmap(dp(72), dp(72)))
        self.note.setText(" ".join(_rune_stat_parts(*rune.pri_eff[:2])))
        self.setToolTip(_rune_rich_tooltip(rune))


# ------------------------------------------------------------
# Efficiency curves
# ------------------------------------------------------------
def _mainstat_label(eff_id: int) -> str:
    return _rune_stat_parts(eff_id, 0)[0] + ("%" if EFFECT_ID_TO_MAINSTAT_KEY.get(eff_id, "").endswith("%") else "")


def _rune_curve_tooltip(item: Tuple[float, Any], idx: int, series_name: str) -> str:
    _eff, payload = item
    rune, eff_curr, eff_hero, eff_legend = payload
    dim = _theme.C["text_dim"]
    cells = []
    for name, colour, eff in (
        (tr("overview.series_current"), _CURRENT, eff_curr),
        (tr("overview.series_hero_max"), _HERO, eff_hero),
        (tr("overview.series_legend_max"), _LEGEND, eff_legend),
    ):
        weight = "700" if name == series_name else "400"  # the hovered curve stands out
        cells.append(
            f"<td style='padding-right:14px'><span style='color:{dim}; font-size:9pt'>{name}</span><br>"
            f"<span style='color:{colour}; font-size:12pt; font-weight:{weight}'>{eff:.1f}%</span></td>"
        )
    footer = (
        f"<span style='color:{dim}; font-size:9pt'>{tr('overview.rank', idx=idx + 1)} · {tr('overview.efficiency')}</span>"
        f"<table cellspacing='0' cellpadding='0'><tr>{''.join(cells)}</tr></table>"
    )
    return _rune_rich_tooltip(rune, footer)


def _artifact_curve_tooltip(item: Tuple[float, Any], idx: int, series_name: str) -> str:
    eff, art = item
    footer = (
        f"<span style='color:{_theme.C['text_dim']}; font-size:9pt'>{tr('overview.rank', idx=idx + 1)}"
        f" · {tr('overview.efficiency')}</span><br><span style='font-size:12pt; font-weight:700'>{eff:.1f}%</span>"
    )
    return _artifact_rich_tooltip(art, footer)


class _IndexedLineChartView(QChartView):
    def __init__(
        self,
        chart: QChart,
        series_entries: List[Tuple[str, QLineSeries, List[Tuple[float, Any]], Callable[[Tuple[float, Any], int, str], str]]],
        zoom_callback: Callable[[int], None] | None = None,
    ):
        super().__init__(chart)
        self._entries = series_entries
        self._zoom_callback = zoom_callback
        self._active_key: Optional[Tuple[str, int]] = None
        self._popup = QFrame(None, Qt.ToolTip | Qt.FramelessWindowHint)
        self._popup.setStyleSheet(
            f"QFrame {{ background: {_theme.C['popup_bg']}; border: 1px solid {_theme.C['popup_border']}; border-radius: 5px; }}"
            "QLabel { color: #e6edf3; padding: 6px 10px; }"
        )
        self._popup_layout = QVBoxLayout(self._popup)
        self._popup_layout.setContentsMargins(0, 0, 0, 0)
        self._popup_label = QLabel("")
        self._popup_label.setTextFormat(Qt.RichText)
        self._popup_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self._popup_label.setWordWrap(False)
        self._popup_layout.addWidget(self._popup_label)
        self.setRenderHint(QPainter.Antialiasing)
        self.setMinimumHeight(dp(210))
        self.setStyleSheet("background: transparent; border: none;")
        self._reset_zoom()
        self.setMouseTracking(True)

        # rubber-band selection state
        self._drag_start: Optional[QPointF] = None
        self._drag_current: Optional[QPointF] = None
        self._is_zoomed: bool = False

        # overlay widget for the selection rectangle
        self._rubber_band = QFrame(self)
        self._rubber_band.setStyleSheet(
            "background: rgba(74, 163, 255, 25); border: 1px solid #4aa3ff;"
        )
        self._rubber_band.hide()

    # -- rubber-band zoom helpers -----------------------

    def _apply_zoom(self, x1: float, x2: float) -> None:
        """Zoom axes to the given X range and fit Y accordingly."""
        if not self._entries:
            return
        start_idx = max(0, int(round(x1)) - 1)
        end_idx = int(round(x2))
        if end_idx <= start_idx:
            return
        for ax in self.chart().axes(Qt.Horizontal):
            ax.setRange(x1, x2)
        self._fit_y(start_idx, end_idx)
        self._is_zoomed = True

    def _reset_zoom(self) -> None:
        if not self._entries:
            return
        n = max(len(items) for _name, _line, items, _tooltip in self._entries)
        for ax in self.chart().axes(Qt.Horizontal):
            ax.setRange(1, max(n, 2))
        self._fit_y(0, n)
        self._is_zoomed = False

    def _fit_y(self, start_idx: int, end_idx: int) -> None:
        all_vals: List[float] = []
        for _, _, items, _ in self._entries:
            for i in range(start_idx, min(end_idx, len(items))):
                all_vals.append(float(items[i][0]))
        if not all_vals:
            return
        min_v, max_v = min(all_vals), max(all_vals)
        pad = max(2.0, (max_v - min_v) * 0.12)
        for ax in self.chart().axes(Qt.Vertical):
            ax.setTickCount(5)  # the last fit left its own count
            ax.setRange(max(0.0, min_v - pad), max_v + pad)
            ax.applyNiceNumbers()

    def _update_rubber_band(self) -> None:
        if self._drag_start is None or self._drag_current is None:
            self._rubber_band.hide()
            return
        plot = self.chart().plotArea()
        x1 = max(self._drag_start.x(), plot.left())
        x2 = min(self._drag_current.x(), plot.right())
        if x1 > x2:
            x1, x2 = x2, x1
        y1 = plot.top()
        y2 = plot.bottom()
        self._rubber_band.setGeometry(int(x1), int(y1), max(1, int(x2 - x1)), int(y2 - y1))
        self._rubber_band.show()

    # -- mouse events ----------------------------------

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            pos = event.position()
            if self.chart().plotArea().contains(pos):
                self._drag_start = pos
                self._drag_current = pos
                self._popup.hide()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._is_zoomed:
            self._reset_zoom()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._drag_start is not None:
            end = event.position()
            start = self._drag_start
            self._drag_start = None
            self._drag_current = None
            self._rubber_band.hide()

            if self._entries:
                plot = self.chart().plotArea()
                px1 = max(start.x(), plot.left())
                px2 = min(end.x(), plot.right())
                if px1 > px2:
                    px1, px2 = px2, px1
                if px2 - px1 > 8:
                    ref_series = self._entries[0][1]
                    v1 = self.chart().mapToValue(QPointF(px1, 0), ref_series)
                    v2 = self.chart().mapToValue(QPointF(px2, 0), ref_series)
                    self._apply_zoom(max(1.0, v1.x()), v2.x())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_start is not None:
            self._drag_current = event.position()
            self._update_rubber_band()
            event.accept()
            return
        # original tooltip logic below
        pos = event.position()
        plot = self.chart().plotArea()
        if not plot.contains(pos):
            self._active_key = None
            self._popup.hide()
            super().mouseMoveEvent(event)
            return
        if not self._entries:
            self._active_key = None
            self._popup.hide()
            super().mouseMoveEvent(event)
            return

        value = self.chart().mapToValue(pos, self._entries[0][1])
        idx = int(round(value.x())) - 1
        if idx < 0:
            self._active_key = None
            self._popup.hide()
            super().mouseMoveEvent(event)
            return

        closest: Optional[Tuple[float, str, int, Tuple[float, Any], Callable[[Tuple[float, Any], int, str], str], QLineSeries]] = None
        for name, series, items, tooltip_fn in self._entries:
            if idx >= len(items):
                continue
            point_eff = float(items[idx][0])
            point_pos = self.chart().mapToPosition(QPointF(float(idx + 1), point_eff), series)
            dx = abs(point_pos.x() - pos.x())
            dy = abs(point_pos.y() - pos.y())
            if dx > 10 or dy > 16:
                continue
            dist = dx + dy
            cand = (dist, name, idx, items[idx], tooltip_fn, series)
            if closest is None or dist < closest[0]:
                closest = cand

        if closest is None:
            self._active_key = None
            self._popup.hide()
            super().mouseMoveEvent(event)
            return

        _, series_name, i, item, tooltip_fn, _ = closest
        active_key = (series_name, i)
        if self._active_key != active_key:
            self._active_key = active_key
            self._popup_label.setText(tooltip_fn(item, i, series_name))
            self._popup.adjustSize()
            gpos = event.globalPosition().toPoint()
            popup_size = self._popup.sizeHint()
            screen = self.screen()
            if screen:
                avail = screen.availableGeometry()
                x = gpos.x() + 14
                y = gpos.y() + 14
                # Flip left if popup would exceed right edge
                if x + popup_size.width() > avail.right():
                    x = gpos.x() - popup_size.width() - 14
                # Flip up if popup would exceed bottom edge
                if y + popup_size.height() > avail.bottom():
                    y = gpos.y() - popup_size.height() - 14
                self._popup.move(x, y)
            else:
                self._popup.move(gpos.x() + 14, gpos.y() + 14)
            self._popup.show()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event) -> None:
        self._active_key = None
        self._popup.hide()
        self._drag_start = None
        self._drag_current = None
        self._rubber_band.hide()
        super().leaveEvent(event)

    def wheelEvent(self, event) -> None:
        if self._zoom_callback is None:
            super().wheelEvent(event)
            return
        if not (event.modifiers() & Qt.ControlModifier):
            super().wheelEvent(event)
            return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        step = -50 if delta > 0 else 50
        self._zoom_callback(step)
        event.accept()


class _BarRows(QWidget):
    """Painted ranked bars: icon, name, bar, count and average efficiency per row."""

    def __init__(self, on_click: Callable[[int], None]):
        super().__init__()
        self.rows: List[Tuple[QIcon, str, int, float]] = []
        self.clickable = True
        self._on_click = on_click
        self._hover = -1
        self.setMouseTracking(True)

    def set_rows(self, rows: List[Tuple[QIcon, str, int, float]], clickable: bool) -> None:
        self.rows, self.clickable, self._hover = rows, clickable, -1
        self.setMinimumHeight(len(rows) * dp(25))
        self.update()

    def _row_height(self) -> int:
        return max(dp(25), min(dp(34), self.height() // max(1, len(self.rows))))

    def _row_at(self, y: float) -> int:
        idx = int(y // self._row_height())
        return idx if 0 <= idx < len(self.rows) else -1

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        idx = self._row_at(event.position().y())
        self.setCursor(Qt.PointingHandCursor if idx >= 0 and self.clickable else Qt.ArrowCursor)
        if idx != self._hover:
            self._hover = idx
            total = sum(n for _icon, _label, n, _eff in self.rows)
            self.setToolTip(f"{self.rows[idx][1]}: {100 * self.rows[idx][2] / total:.0f}%" if idx >= 0 else "")
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = -1
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        idx = self._row_at(event.position().y())
        if event.button() == Qt.LeftButton and idx >= 0 and self.clickable:
            self._on_click(idx)

    def paintEvent(self, event) -> None:  # noqa: N802
        if not self.rows:
            return
        c = _theme.C
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        row_h = self._row_height()
        peak = max(n for _icon, _label, n, _eff in self.rows) or 1
        icon_w = dp(28) if any(not row[0].isNull() for row in self.rows) else 0
        label_x, label_w, num_w, eff_w = dp(6) + icon_w, dp(114), dp(42), dp(66)
        bar_x = label_x + label_w
        bar_w = max(dp(20), self.width() - bar_x - num_w - eff_w - dp(6))
        bold = QFont(self.font())
        bold.setWeight(QFont.DemiBold)
        fm = QFontMetrics(self.font())
        for i, (icon, label, n, eff) in enumerate(self.rows):
            y = i * row_h
            if i == self._hover and self.clickable:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(c["bg_card"]))
                p.drawRoundedRect(QRectF(0, y + 1, self.width(), row_h - 2), dp(6), dp(6))
            if not icon.isNull():
                icon.paint(p, QRect(dp(6), y + (row_h - dp(20)) // 2, dp(20), dp(20)))
            p.setFont(self.font())
            p.setPen(QColor(c["text"]))
            p.drawText(QRect(label_x, y, label_w - dp(6), row_h), Qt.AlignVCenter | Qt.AlignLeft,
                       fm.elidedText(label, Qt.ElideRight, label_w - dp(6)))
            track = QRectF(bar_x, y + row_h / 2 - dp(4), bar_w, dp(8))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c["bg_input"]))
            p.drawRoundedRect(track, dp(4), dp(4))
            fill = QColor(c["accent"])
            p.setBrush(fill.lighter(120) if i == self._hover else fill)
            p.drawRoundedRect(QRectF(bar_x, track.y(), max(dp(8), bar_w * n / peak), dp(8)), dp(4), dp(4))
            p.setPen(QColor(c["text_dim"]))
            p.drawText(QRect(bar_x + bar_w, y, num_w, row_h), Qt.AlignVCenter | Qt.AlignRight, str(n))
            p.setFont(bold)
            p.setPen(eff_colour(eff))
            p.drawText(QRect(bar_x + bar_w + num_w, y, eff_w, row_h), Qt.AlignVCenter | Qt.AlignRight, f"{eff:.1f}%")
        p.end()


class _RuneSetBars(_Card):
    """Rune sets as ranked bars, largest first; a click drills down: set -> slots -> main stats."""

    selected = Signal()  # the user went a level down or up

    def __init__(self):
        super().__init__()
        c = _theme.C
        self._stack: List[Tuple[str, Ranked]] = [("", [])]  # drill path: (label, runes), all runes first
        self._groups: List[Ranked] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(dp(14), dp(10), dp(8), dp(10))
        lay.setSpacing(dp(6))
        head = QHBoxLayout()
        head.setSpacing(dp(6))
        self._back = QPushButton("‹")
        self._back.setFixedSize(dp(26), dp(26))
        self._back.setCursor(Qt.PointingHandCursor)
        self._back.setStyleSheet("QPushButton { padding: 0px; min-height: 0px; font-size: 14pt; font-weight: 700; }")
        self._back.clicked.connect(self._go_back)
        head.addWidget(self._back)
        self._title = _label("font-size: 13pt; font-weight: 700;")
        head.addWidget(self._title, 1)
        self._eff = _label(f"color: {c['text_dim']}; font-size: 10.5pt; padding-right: {dp(12)}px;")
        head.addWidget(self._eff)
        lay.addLayout(head)
        self._bars = _BarRows(self._drill)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(self._bars)
        lay.addWidget(scroll, 1)

    def set_runes(self, ranked: Ranked) -> None:
        self._stack = [("", ranked)]
        self._rebuild()

    def selection(self) -> Tuple[List[str], Ranked]:
        return [label for label, _runes in self._stack[1:]], self._stack[-1][1]

    def _rebuild(self) -> None:
        path, runes = self.selection()
        level = len(path)
        groups: Dict[Any, Ranked] = {}
        for item in runes:
            rune = item[1]
            key = (rune.set_id, rune.slot_no, rune.pri_eff[0] if rune.pri_eff else 0)[level]
            groups.setdefault(int(key or 0), []).append(item)
        ranked = sorted(groups.items(), key=lambda kv: kv[0] if level == 1 else -len(kv[1]))
        name = (lambda sid: SET_NAMES.get(sid, f"Set {sid}"), lambda slot: f"{tr('ui.slot')} {slot}", _mainstat_label)[level]
        icon = (lambda sid: _rune_set_icon_cached(str(_ASSETS), sid)) if level == 0 else lambda _key: QIcon()
        self._groups = [items for _key, items in ranked]
        self._bars.set_rows([(icon(key), name(key), len(items), _average(items)) for key, items in ranked],
                            clickable=level < 2)
        self._title.setText(" · ".join(path) or tr("overview.rune_sets"))
        self._title.setToolTip(tr("overview.drill_hint") if level < 2 else "")
        self._eff.setText(tr("card.eff_average"))
        self._back.setVisible(level > 0)

    def _drill(self, idx: int) -> None:
        self._stack.append((self._bars.rows[idx][1], self._groups[idx]))
        self._rebuild()
        self.selected.emit()

    def _go_back(self) -> None:
        self._stack.pop()
        self._rebuild()
        self.selected.emit()


class _CurveCard(_Card):
    """Efficiency by rank as curves, with the legend in the header."""

    def __init__(self, zoom_callback: Callable[[int], None]):
        super().__init__()
        self._zoom_callback = zoom_callback
        self._body = QVBoxLayout(self)
        self._body.setContentsMargins(dp(14), dp(10), dp(10), dp(6))
        self._body.setSpacing(dp(4))
        self.head = QHBoxLayout()
        self.head.setSpacing(dp(8))
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self._title = _label("font-size: 13pt; font-weight: 700;")
        self._legend = _label("font-size: 10.5pt;")
        texts.addWidget(self._title)
        texts.addWidget(self._legend)
        self.head.addLayout(texts, 1)
        self._body.addLayout(self.head)
        self._view: QChartView | None = None

    def show_curves(self, title: str, curves: List[Tuple[str, str, Ranked, Callable]], bands: bool = False) -> None:
        """*curves*: (name, colour, items by rank, tooltip); *bands* fills the space between them."""
        c = _theme.C
        self._title.setText(title)
        self._legend.setText("&nbsp;&nbsp;&nbsp;".join(
            f"<span style='color:{colour}'>●</span> <span style='color:{c['text_dim']}'>{name}</span>"
            for name, colour, _items, _tooltip in curves))
        chart = QChart()
        chart.setBackgroundVisible(False)
        chart.legend().hide()
        chart.setMargins(QMargins(0, 0, 0, 0))
        chart.layout().setContentsMargins(0, 0, 0, 0)
        lines = []
        for i, (_name, colour, items, _tooltip) in enumerate(curves):
            line = QLineSeries()
            pen = QPen(QColor(colour))
            pen.setWidthF(1.0 if bands and i else 2.5)  # the first curve is the one that counts
            line.setPen(pen)
            line.append([QPointF(rank, eff) for rank, (eff, _item) in enumerate(items, start=1)])
            lines.append(line)
        areas = []
        if bands:
            for (_name, colour, _items, _tooltip), upper, lower in zip(curves[1:], lines[1:], lines):
                area = QAreaSeries(upper, lower)
                fill = QColor(colour)
                fill.setAlpha(55)
                area.setBrush(fill)
                area.setPen(QPen(Qt.NoPen))
                areas.append(area)
        for series in (*areas, *reversed(lines)):
            chart.addSeries(series)
        axis_x, axis_y = QValueAxis(), QValueAxis()
        axis_x.setLabelFormat("%d")
        axis_y.setLabelFormat("%d%%")
        small = self.font()
        small.setPointSizeF(10)
        for axis, side in ((axis_x, Qt.AlignBottom), (axis_y, Qt.AlignLeft)):
            axis.setLabelsFont(small)
            axis.setLabelsColor(QColor(c["text_dim"]))
            axis.setGridLineColor(QColor(c["border"]))
            axis.setLinePenColor(QColor(c["border"]))
            chart.addAxis(axis, side)
            for series in (*areas, *lines):
                series.attachAxis(axis)
        axis_x.setGridLineVisible(False)
        view = _IndexedLineChartView(
            chart,
            [(name, line, items, tooltip) for (name, _colour, items, tooltip), line in zip(curves, lines)],
            zoom_callback=self._zoom_callback,
        )
        if self._view is not None:
            self._view.hide()
            self._view.deleteLater()
        self._view = view
        self._body.addWidget(view, 1)


# ------------------------------------------------------------
# Overview widget
# ------------------------------------------------------------
class OverviewWidget(QWidget):
    _WIDE = 1150  # dp; from this width on the five figures fit into one row

    def __init__(self, parent=None):
        super().__init__(parent)
        self._account: Optional[AccountData] = None
        self._runes: Ranked = []

        self._views = QStackedLayout(self)
        self._empty = _label(f"color: {_theme.C['text_dim']}; font-size: 13pt;", Qt.AlignCenter)
        self._empty.setWordWrap(True)
        self._empty.setContentsMargins(dp(60), 0, dp(60), 0)
        self._empty.setText(tr("overview.empty"))
        self._views.addWidget(self._empty)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self._views.addWidget(scroll)
        page = QWidget()
        scroll.setWidget(page)
        outer = QVBoxLayout(page)
        outer.setContentsMargins(dp(4), dp(4), dp(8), dp(8))
        outer.setSpacing(dp(12))

        self._facts = QGridLayout()
        self._facts.setSpacing(dp(12))
        outer.addLayout(self._facts)
        self._units, self._rune_fact, self._attribute, self._type, self._best = (_FactCard() for _ in range(5))
        self._fact_cards = (self._units, self._rune_fact, self._attribute, self._type, self._best)
        self._facts_wide: Optional[bool] = None

        body = QHBoxLayout()
        body.setSpacing(dp(12))
        outer.addLayout(body, 1)
        curves = QVBoxLayout()
        curves.setSpacing(dp(12))
        body.addLayout(curves, 5)
        self._rune_curves = _CurveCard(self._change_top_n)
        self._artifact_curves = _CurveCard(self._change_top_n)
        curves.addWidget(self._rune_curves, 1)
        curves.addWidget(self._artifact_curves, 1)
        self._top_n = SegmentedChoice([(str(n), n) for n in (100, 400, 800, 1000)])
        self._top_n.setCurrentIndex(self._top_n.findData(400))
        self._top_n.currentIndexChanged.connect(lambda _index: self._show_curves())
        top = _label(f"color: {_theme.C['text_dim']}; font-size: 10.5pt;")
        top.setText("Top")
        self._rune_curves.head.addWidget(top)
        self._rune_curves.head.addWidget(self._top_n)
        self._sets = _RuneSetBars()
        self._sets.selected.connect(self._show_rune_curves)
        self._sets.setMinimumWidth(dp(335))
        body.addWidget(self._sets, 2)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        wide = self.width() >= dp(self._WIDE)
        if wide != self._facts_wide:
            self._facts_wide = wide
            for i, card in enumerate(self._fact_cards):
                if wide:
                    self._facts.addWidget(card, 0, i * 6, 1, 6)
                else:  # three above two
                    self._facts.addWidget(card, i // 3, (i % 3) * (10 if i < 3 else 15), 1, 10 if i < 3 else 15)
            for column in range(30):
                self._facts.setColumnStretch(column, 1)

    # -- public API ------------------------------------
    def set_data(self, account: AccountData | None) -> None:
        self._account = account
        self._views.setCurrentIndex(0 if account is None else 1)
        if account is None:
            return

        def best_first(items) -> Ranked:
            return sorted(items, key=lambda item: -item[0])

        self._runes = best_first(ranked_rune_items(account.runes))
        artifacts = best_first(ranked_artifact_items(account.artifacts))
        self._artifacts = [[item for item in artifacts if int(item[1].type_ or 0) == kind] for kind in (1, 2)]

        units = account.units_by_id.values()
        elements = Counter(int(unit.attribute or 0) for unit in units)
        self._units.show_figures(tr("overview.monsters"), _number(len(units)), "6★",
                                 _number(sum(int(unit.unit_class or 0) == 6 for unit in units)))
        self._units.bar.set_parts([
            (element_colour(name), elements[code], tr(f"collection.elem.{name}")) for code, name in _ELEMENTS.items()])
        self._rune_fact.show_quality(tr("overview.runes"), self._runes, len(self._runes), RUNE_TIERS)
        for kind, card, ranked, name in ((1, self._attribute, self._artifacts[0], "overview.series_attr_art"),
                                         (2, self._type, self._artifacts[1], "overview.series_type_art")):
            count = sum(int(art.type_ or 0) == kind for art in account.artifacts)
            card.show_quality(tr(name), ranked, count, ARTIFACT_TIERS)
        self._best.show_best(self._runes)
        self._sets.set_runes(self._runes)
        self._show_curves()

    def retranslate(self) -> None:
        self._empty.setText(tr("overview.empty"))
        self.set_data(self._account)

    # -- curves ----------------------------------------
    def _change_top_n(self, step: int) -> None:
        """Ctrl + mouse wheel over a chart: fewer or more ranks."""
        index = self._top_n.currentIndex() + (1 if step > 0 else -1)
        if 0 <= index < 4:
            self._top_n.setCurrentIndex(index)

    def _show_curves(self) -> None:
        self._show_rune_curves()
        top_n = self._top_n.currentData()
        self._artifact_curves.show_curves(tr("overview.art_eff"), [
            (tr("overview.series_attr_art"), _ATTRIBUTE, self._artifacts[0][:top_n], _artifact_curve_tooltip),
            (tr("overview.series_type_art"), _TYPE, self._artifacts[1][:top_n], _artifact_curve_tooltip),
        ])

    def _show_rune_curves(self) -> None:
        """The runes chosen in the set list: what they have and what gems and grinds could still add."""
        path, runes = self._sets.selection()
        rows = [(rune, eff, rune_efficiency_max(rune, "hero"), rune_efficiency_max(rune, "legend"))
                for eff, rune in runes[:self._top_n.currentData()]]
        self._rune_curves.show_curves(" · ".join([tr("overview.rune_eff"), *path]), [
            (tr(name), colour, [(row[i], row) for row in rows], _rune_curve_tooltip)
            for i, (name, colour) in enumerate((
                ("overview.series_current", _CURRENT), ("overview.series_hero_max", _HERO),
                ("overview.series_legend_max", _LEGEND)), start=1)
        ], bands=True)
