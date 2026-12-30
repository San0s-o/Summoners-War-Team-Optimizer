"""Start page: which sets and slots are strong or weak, how good runes and artifacts are, and the fastest sets."""
from __future__ import annotations

from collections import Counter
from typing import Any, Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QEvent, QMargins, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QBoxLayout, QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QStackedLayout,
    QToolTip, QVBoxLayout, QWidget,
)
from PySide6.QtCharts import QAreaSeries, QChart, QChartView, QLineSeries, QValueAxis

from desktop_app.domain.models import AccountData
from desktop_app.domain.presets import SET_NAMES, EFFECT_ID_TO_MAINSTAT_KEY
from desktop_app.engine.efficiency import fastest_builds, rune_efficiency_max, rune_spd, sub_spd
from desktop_app.i18n import get_language, tr
from desktop_app.services.overview_analytics import ranked_artifact_items, ranked_rune_items
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.siege_cards_widget import (
    _ASSETS, _STAR_H, _STAR_SLOTS, _STAR_W, RuneStar, _artifact_rich_tooltip, _rune_rich_tooltip, _rune_set_icon_cached,
    _rune_stat_parts, slot_icon,
)
from desktop_app.ui.widgets import chips
from desktop_app.ui.widgets.card_grid import ARTIFACT_TIERS, eff_colour
from desktop_app.ui.widgets.close_button import CloseButton, _mix
from desktop_app.ui.widgets.selection_combos import _NoScrollComboBox
from desktop_app.ui.widgets.unit_build_editor_widget import SegmentedChoice

Ranked = List[Tuple[float, Any]]  # (efficiency, rune or artifact), best first
_CURRENT, _HERO, _LEGEND, _ATTRIBUTE, _TYPE = "#ffb020", "#4aa3ff", "#2fd27f", "#76d4c3", "#a879ff"
_WEAK, _EVEN, _STRONG = "#c97a1a", "#2b3640", "#2f9c8a"  # below, at and above the account's average
# name, set of four runes, set of the other two (0 = any)
_SPEED_BUILDS = (("Vio Broken", 13, 0), ("Vio Will", 13, 15), ("Swift Broken", 3, 0), ("Swift Will", 3, 15),
                 ("Despair Broken", 10, 0), ("Despair Will", 10, 15), ("Nem Nem Will", 14, 15))
_TOP_BUILDS = (1, 5)  # Vio Will and Despair Will, the fastest three of each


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


def _title_label() -> QLabel:
    return _label("font-size: 13pt; font-weight: 700;")


def _set_icon(set_id: int) -> QIcon:
    return _rune_set_icon_cached(str(_ASSETS), set_id)


class _SubTitle(QLabel):
    """Beside a title: only there while it fits, never cut in the middle of a word."""

    def __init__(self):
        super().__init__()
        self.setStyleSheet(f"color: {_theme.C['text_dim']}; font-size: 10.5pt;")
        self.setMinimumWidth(1)

    def paintEvent(self, event) -> None:  # noqa: N802
        if self.width() >= self.sizeHint().width():
            super().paintEvent(event)


# ------------------------------------------------------------
# Sets and slots
# ------------------------------------------------------------
class _SetGrid(QWidget):
    """The average efficiency of every set and slot against the whole account. A click picks a set, a slot or both,
    a second one lets go."""

    picked = Signal(int, int)  # set id, slot; 0 = all
    HEAD, ROW, NAME, COUNT = 42, 25, 144, 40

    def __init__(self):
        super().__init__()
        c = _theme.C
        self.sets: List[int] = []
        self._cells: Dict[Tuple[int, int], Tuple[int, float]] = {}  # (set, slot; 0 = all) -> number, average
        self._stones = [slot_icon(slot, c["text"], c["accent"]) for slot in range(1, 7)]
        self.selection = self._hover = (0, 0)
        self.setMouseTracking(True)
        self.setMinimumWidth(dp(self.NAME + self.COUNT + 6 * 38))

    def set_runes(self, ranked: Ranked) -> None:
        groups: Dict[Tuple[int, int], List[float]] = {}
        for eff, rune in ranked:
            set_id, slot = int(rune.set_id or 0), int(rune.slot_no or 0)
            for key in ((set_id, slot), (set_id, 0), (0, slot), (0, 0)):
                groups.setdefault(key, []).append(eff)
        self._cells = {key: (len(effs), sum(effs) / len(effs)) for key, effs in groups.items()}
        self.sets = sorted((set_id for set_id, slot in groups if set_id and not slot), key=lambda set_id: -self._cells[set_id, 0][0])
        self.setMinimumHeight(dp(self.HEAD) + len(self.sets) * dp(self.ROW))
        self.update()

    def select(self, set_id: int, slot: int) -> None:
        self.selection = (set_id, slot)
        self.update()

    def _row_height(self) -> float:
        return min(dp(58), (self.height() - dp(self.HEAD)) / max(1, len(self.sets)))

    def _rect(self, row: int, slot: int) -> QRectF:
        """Row -1 holds the slots, slot 0 the names."""
        left = dp(self.NAME + self.COUNT)
        width, height = (self.width() - left) / 6, self._row_height()
        y, h = (0.0, float(dp(self.HEAD))) if row < 0 else (dp(self.HEAD) + row * height, height)
        return QRectF(left + (slot - 1) * width, y, width, h) if slot else QRectF(0, y, left, h)

    def key_at(self, pos: QPointF) -> Tuple[int, int]:
        for row, set_id in enumerate((0, *self.sets), start=-1):
            for slot in range(7):
                if self._rect(row, slot).contains(pos) and (set_id, slot) in self._cells:
                    return set_id, slot
        return 0, 0

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        hover = self.key_at(event.position())
        if hover != self._hover:
            self._hover = hover
            self.setCursor(Qt.PointingHandCursor if hover != (0, 0) else Qt.ArrowCursor)
            self.update()

    def leaveEvent(self, _event) -> None:  # noqa: N802
        self._hover = (0, 0)
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        key = self.key_at(event.position())
        if event.button() == Qt.LeftButton and key != (0, 0):
            self.picked.emit(*((0, 0) if key == self.selection else key))

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.ToolTip:
            set_id, slot = key = self.key_at(QPointF(event.pos()))
            text = ""
            if key != (0, 0) and key in self._cells:
                count, average = self._cells[key]
                name = " · ".join(filter(None, (SET_NAMES.get(set_id, "") if set_id else "", f"{tr('ui.slot')} {slot}" if slot else "")))
                text = f"<b>{name}</b><br>{tr('overview.n_runes', n=_number(count))}, Ø {average:.1f}%<br>{tr('overview.grid_hint')}"
            QToolTip.showText(event.globalPos(), text, self)
            return True
        return super().event(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        c = _theme.C
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        text, dim, accent = QColor(c["text"]), QColor(c["text_dim"]), QColor(c["accent"])
        bold = QFont(self.font())
        bold.setPointSizeF(11)
        bold.setWeight(QFont.DemiBold)
        small = QFont(bold)
        small.setWeight(QFont.Normal)
        average = self._cells.get((0, 0), (0, 0.0))[1]
        side = dp(36)
        for slot, stone in enumerate(self._stones, start=1):
            rect = self._rect(-1, slot)
            on = self.selection == (0, slot) or self._hover == (0, slot)
            stone.paint(p, QRect(round(rect.center().x() - side / 2), dp(1), side, side), Qt.AlignCenter,
                        QIcon.Normal, QIcon.On if on else QIcon.Off)
        for row, set_id in enumerate(self.sets):
            name = self._rect(row, 0)
            if self._hover == (set_id, 0) or self.selection == (set_id, 0):
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(c["highlight_bg"] if self.selection == (set_id, 0) else c["bg_card"]))
                p.drawRoundedRect(name.adjusted(0, 1, -dp(4), -1), dp(5), dp(5))
            icon = dp(19)
            _set_icon(set_id).paint(p, QRect(dp(5), round(name.center().y() - icon / 2), icon, icon))
            p.setFont(bold)
            p.setPen(text)
            p.drawText(QRectF(dp(31), name.y(), dp(self.NAME - 31), name.height()), Qt.AlignVCenter | Qt.AlignLeft, SET_NAMES.get(set_id, f"Set {set_id}"))
            p.setFont(small)
            p.setPen(dim)
            p.drawText(QRectF(dp(self.NAME), name.y(), dp(self.COUNT - 10), name.height()), Qt.AlignVCenter | Qt.AlignRight,
                       str(self._cells[set_id, 0][0]))
            p.setFont(bold)
            for slot in range(1, 7):
                rect = self._rect(row, slot).adjusted(dp(1.5), dp(1.5), -dp(1.5), -dp(1.5))
                cell = self._cells.get((set_id, slot))
                off = max(-1.0, min(1.0, (cell[1] - average) / 11)) if cell else 0.0  # 11% apart is as strong as it gets
                fill = _mix(QColor(_EVEN), QColor(_STRONG if off > 0 else _WEAK), abs(off)) if cell else QColor(c["bg_input"])
                chosen = self.selection in ((set_id, slot), (set_id, 0), (0, slot))
                p.setPen(QPen(accent, dp(2)) if chosen else QPen(text, 1) if cell and self._hover == (set_id, slot) else Qt.NoPen)
                p.setBrush(fill)
                p.drawRoundedRect(rect, dp(5), dp(5))
                if cell:
                    p.setPen(text)
                    p.drawText(rect, Qt.AlignCenter, f"{cell[1]:.0f}")
        p.end()


class _Scale(QWidget):
    """weak [colours of the grid] strong"""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(dp(20))

    def sizeHint(self) -> QSize:  # noqa: N802
        fm = self.fontMetrics()
        return QSize(fm.horizontalAdvance(tr("overview.weak") + tr("overview.strong")) + dp(78), dp(20))

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        fm, rect = p.fontMetrics(), QRectF(self.rect())
        left, right = fm.horizontalAdvance(tr("overview.weak")) + dp(6), fm.horizontalAdvance(tr("overview.strong")) + dp(6)
        p.setPen(QColor(_theme.C["text_dim"]))
        p.drawText(rect, Qt.AlignVCenter | Qt.AlignLeft, tr("overview.weak"))
        p.drawText(rect, Qt.AlignVCenter | Qt.AlignRight, tr("overview.strong"))
        bar = QRectF(left, rect.center().y() - dp(5), rect.width() - left - right, dp(10))
        colours = QLinearGradient(bar.topLeft(), bar.topRight())
        for at, colour in ((0.0, _WEAK), (0.5, _EVEN), (1.0, _STRONG)):
            colours.setColorAt(at, QColor(colour))
        p.setPen(Qt.NoPen)
        p.setBrush(colours)
        p.drawRoundedRect(bar, dp(5), dp(5))
        p.end()


class _RuneFilter(QWidget):
    """Set, slot and main stat of the runes in the graphs."""

    changed = Signal(int, int, int)  # set id, slot, effect id of the main stat; 0 = all

    def __init__(self):
        super().__init__()
        c = _theme.C
        flow = chips.FlowLayout(self, spacing=dp(5))
        self.sets, self.mains = _NoScrollComboBox(), _NoScrollComboBox()
        self.sets.setIconSize(QSize(dp(18), dp(18)))
        flow.addWidget(self.sets)
        self.slots = {}
        for slot in range(1, 7):
            button = chips.chip(flow, icon=slot_icon(slot, c["text"], c["accent"]))
            button.setIconSize(QSize(dp(30), dp(30)))
            button.setFixedWidth(dp(32))
            button.setStyleSheet("QPushButton { background: transparent; border: none; border-bottom: 2px solid transparent; padding: 0px; }"
                                 f"QPushButton:checked {{ border-bottom-color: {c['accent']}; border-radius: 0px; }}")
            button.clicked.connect(lambda on, slot=slot: self.changed.emit(self.sets.currentData(), slot if on else 0, self.mains.currentData()))
            self.slots[slot] = button
        flow.addWidget(self.mains)
        self.reset = CloseButton()
        self.reset.clicked.connect(lambda: self.changed.emit(0, 0, 0))
        policy = self.reset.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.reset.setSizePolicy(policy)
        flow.addWidget(self.reset)
        for box in (self.sets, self.mains):
            box.currentIndexChanged.connect(lambda _index: self.changed.emit(self.sets.currentData(), self.slot(), self.mains.currentData()))

    def slot(self) -> int:
        return next((slot for slot, button in self.slots.items() if button.isChecked()), 0)

    def show_choice(self, set_ids: List[int], mains: List[int], chosen: Tuple[int, int, int]) -> None:
        for box, everything, entries, value in (
            (self.sets, tr("overview.all_sets"), [(_set_icon(sid), SET_NAMES.get(sid, f"Set {sid}"), sid) for sid in set_ids], chosen[0]),
            (self.mains, tr("overview.all_mains"), [(QIcon(), _mainstat_label(eff_id), eff_id) for eff_id in mains], chosen[2]),
        ):
            box.blockSignals(True)
            box.clear()
            box.addItem(everything, 0)
            for icon, name, data in entries:
                box.addItem(icon, name, data)
            box.setCurrentIndex(max(0, box.findData(value)))
            box.blockSignals(False)
        for slot, button in self.slots.items():
            button.setChecked(slot == chosen[1])
            button.setToolTip(f"{tr('ui.slot')} {slot}")
            button.setAccessibleName(button.toolTip())
        self.reset.setToolTip(tr("rune_opt.filter_reset"))
        self.reset.setAccessibleName(tr("rune_opt.filter_reset"))
        self.reset.setVisible(any(chosen))


class _Histogram(QWidget):
    """How many runes there are in every 5% of efficiency; those from 100% on stand out."""

    def __init__(self):
        super().__init__()
        self.first, self.counts, self._open = 0, [], False
        self._hover = -1
        self.setMinimumHeight(dp(170))
        self.setMouseTracking(True)

    def set_runes(self, everything: Ranked, shown: Ranked) -> None:
        """The steps fit all runes, so a filter does not move them; the few worst share the first step."""
        effs = [eff for eff, _rune in everything]
        self.first = int(effs[-1 - len(effs) // 200] // 5 * 5) if effs else 0
        self._open = bool(effs) and effs[-1] < self.first
        self.counts = [0] * (int((effs[0] - self.first) // 5) + 1 if effs else 0)
        for eff, _rune in shown:
            self.counts[max(0, int((eff - self.first) // 5))] += 1
        self.update()

    def _slot_width(self) -> float:
        return self.width() / max(1, len(self.counts))

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        hover = int(event.position().x() // self._slot_width())
        if hover != self._hover:
            self._hover = hover
            self.update()

    def leaveEvent(self, _event) -> None:  # noqa: N802
        self._hover = -1
        self.update()

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.ToolTip:
            i, text = int(event.pos().x() // self._slot_width()), ""
            if 0 <= i < len(self.counts):
                low = self.first + 5 * i
                name = f"&lt; {low + 5}%" if self._open and i == 0 else f"{low}–{low + 5}%"
                share = 100 * self.counts[i] / max(1, sum(self.counts))
                text = f"<b>{name}</b><br>{tr('overview.n_runes', n=_number(self.counts[i]))} ({share:.0f}%)"
            QToolTip.showText(event.globalPos(), text, self)
            return True
        return super().event(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        c = _theme.C
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        font = QFont(self.font())
        font.setPointSizeF(10)
        p.setFont(font)
        line = p.fontMetrics().height()
        width, floor, peak = self._slot_width(), self.height() - line - dp(4), max(self.counts, default=0) or 1
        for i, count in enumerate(self.counts):
            low, x = self.first + 5 * i, i * width
            p.setPen(QColor(c["text_dim"]))
            p.drawText(QRectF(x, self.height() - line, width, line), Qt.AlignCenter, f"<{low + 5}" if self._open and i == 0 else str(low))
            if not count:
                continue
            height = max(dp(2), (floor - line - dp(2)) * count / peak)
            colour = QColor(c["accent"] if low >= 100 else "#4d6b73")
            bar = QRectF(x + dp(1.5), floor - height, width - dp(3), height)
            p.setPen(Qt.NoPen)
            p.setBrush(colour.lighter(118) if i == self._hover else colour)
            p.drawRoundedRect(bar, dp(4), dp(4))
            if height > dp(8):
                p.drawRect(bar.adjusted(0, height / 2, 0, 0))  # only the top is round
            p.setPen(QColor(c["text"] if i == self._hover else c["text_dim"]))
            p.drawText(QRectF(x - dp(6), bar.y() - line - dp(1), width + dp(12), line), Qt.AlignCenter, str(count))
        p.end()


# ------------------------------------------------------------
# Fastest sets
# ------------------------------------------------------------
class _SpeedStar(RuneStar):
    """The runes of a build as in the game, each with its SPD and the sum in the middle."""

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if not self._runes:
            return
        c = _theme.C
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.width() / _STAR_W, self.height() / _STAR_H)
        font = QFont(self.font())
        font.setBold(True)
        font.setPixelSize(13)
        p.setFont(font)
        for slot, (x, y) in enumerate(_STAR_SLOTS, start=1):
            label = QRectF(x - 17, y + 13, 34, 17)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 190))
            p.drawRoundedRect(label, 8, 8)
            p.setPen(QColor(c["text"]))
            p.drawText(label, Qt.AlignCenter, f"+{rune_spd(self._runes[slot])}")
        p.setPen(QPen(QColor(c["accent"]), 1.5))
        p.setBrush(QColor(c["bg_input"]))
        p.drawEllipse(QPointF(_STAR_W / 2, _STAR_H / 2), 30, 30)
        font.setPixelSize(22)
        p.setFont(font)
        p.setPen(QColor(c["accent"]))
        p.drawText(QRectF(76, 107, 80, 26), Qt.AlignCenter, f"+{sum(map(rune_spd, self._runes.values()))}")
        font.setPixelSize(11)
        p.setFont(font)
        p.setPen(QColor(c["text_dim"]))
        p.drawText(QRectF(76, 130, 80, 13), Qt.AlignCenter, "SPD")
        p.end()


class _FastestSets(_Card):
    """Pick a build on the left, it shows as a rune star on the right."""

    def __init__(self):
        super().__init__()
        c = _theme.C
        self._builds: Dict[int, Dict[int, Any]] = {}  # button id -> build; a row has its index, its top three 10 * (index + 1) + rank
        lay = QVBoxLayout(self)
        lay.setContentsMargins(dp(14), dp(10), dp(14), dp(10))
        lay.setSpacing(dp(6))
        head = QHBoxLayout()
        head.setSpacing(dp(10))
        self._title, self._sub = _title_label(), _SubTitle()
        head.addWidget(self._title)
        head.addWidget(self._sub, 1)
        lay.addLayout(head)
        body = QHBoxLayout()
        body.setSpacing(dp(14))
        lay.addLayout(body, 1)
        left = QVBoxLayout()
        left.setSpacing(dp(4))
        body.addLayout(left, 1)
        self._group = QButtonGroup(self)
        self._values: Dict[int, QLabel] = {}
        style = (f"QPushButton {{ background: {c['bg_card']}; border: 1px solid transparent; border-radius: {dp(7)}px;"
                 f" padding: {dp(3)}px {dp(9)}px; min-height: {dp(22)}px; text-align: left; font-weight: 600; }}"
                 f"QPushButton:hover {{ border-color: {c['border_hover']}; }}"
                 f"QPushButton:checked {{ background: {c['highlight_bg']}; border-color: {c['accent']}; }}")
        for i, (name, set_id, _rest) in enumerate(_SPEED_BUILDS):
            button = QPushButton(_set_icon(set_id), f" {name}")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setIconSize(QSize(dp(19), dp(19)))
            button.setStyleSheet(style)
            row = QHBoxLayout(button)
            row.setContentsMargins(0, 0, dp(10), 0)
            value = _label(f"color: {c['accent']}; font-size: 13pt; font-weight: 700;", Qt.AlignRight | Qt.AlignVCenter)
            value.setAttribute(Qt.WA_TransparentForMouseEvents)
            row.addStretch(1)
            row.addWidget(value)
            self._group.addButton(button, i)
            self._values[i] = value
            left.addWidget(button)
        left.addSpacing(dp(8))
        self._top_title = _label(f"color: {c['text_dim']}; font-size: 10.5pt;")
        left.addWidget(self._top_title)
        top = QGridLayout()
        top.setSpacing(dp(4))
        for i in _TOP_BUILDS:
            name = _label("font-weight: 600;")
            name.setText(_SPEED_BUILDS[i][0])
            top.addWidget(name, i, 0)
            for rank in range(3):
                button = QPushButton()
                button.setCheckable(True)
                button.setCursor(Qt.PointingHandCursor)
                button.setStyleSheet(style + f"QPushButton {{ color: {c['accent']}; font-weight: 700; text-align: center; padding: {dp(3)}px {dp(5)}px; }}")
                self._group.addButton(button, 10 * (i + 1) + rank)
                top.addWidget(button, i, rank + 1)
                top.setColumnStretch(rank + 1, 1)
        left.addLayout(top)
        self._group.idToggled.connect(lambda key, on: on and self.star.set_runes(self._builds.get(key, {})))
        left.addSpacing(dp(6))
        left.addStretch(1)
        self._subs = _label("font-size: 11pt;")
        left.addWidget(self._subs)
        self._stage = QWidget()
        self._stage.setMinimumSize(dp(190), dp(204))
        self._stage.installEventFilter(self)
        body.addWidget(self._stage, 1)
        self.star = _SpeedStar(_ASSETS, {}, 190)
        self.star.setParent(self._stage)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self._stage and event.type() == QEvent.Resize:  # the star fills the space, but never claims it
            width = min(self._stage.width(), round(self._stage.height() * _STAR_W / _STAR_H), dp(380))
            self.star.setFixedSize(width, round(width * _STAR_H / _STAR_W))
            self.star.move((self._stage.width() - self.star.width()) // 2, (self._stage.height() - self.star.height()) // 2)
        return super().eventFilter(watched, event)

    def set_runes(self, runes: List[Any]) -> None:
        self._title.setText(tr("overview.fastest"))
        self._sub.setText(tr("overview.fastest_sub"))
        self._sub.setToolTip(tr("overview.fastest_tip"))
        self._top_title.setText(tr("overview.fastest_top"))
        self._builds = {}
        for i, (_name, set_id, rest) in enumerate(_SPEED_BUILDS):
            found = fastest_builds(runes, set_id, rest, 3 if i in _TOP_BUILDS else 1)
            self._builds.update({i: build for build in found[:1]})
            if i in _TOP_BUILDS:
                self._builds.update({10 * (i + 1) + rank: build for rank, build in enumerate(found)})
        for button in self._group.buttons():
            key = self._group.id(button)
            build = self._builds.get(key)
            speed = f"+{sum(map(rune_spd, build.values()))}" if build else "–"
            button.setEnabled(bool(build))
            self._values[key].setText(speed) if key in self._values else button.setText(speed)
        chosen = self._group.checkedId()
        if self._builds and chosen not in self._builds:
            self._group.button(next(iter(self._builds))).setChecked(True)  # shows it as well
        else:
            self.star.set_runes(self._builds.get(chosen, {}))
        counts = [(least, sum(sub_spd(rune) >= least for rune in runes)) for least in (20, 25, 30)]
        self._subs.setText("<table width='100%' cellspacing='0' cellpadding='2'>" + "".join(
            f"<tr><td style='color:{_theme.C['text_dim']}'>{tr('overview.sub_spd', n=least)}</td>"
            f"<td align='right'><b>{tr('overview.n_runes', n=_number(count))}</b></td></tr>" for least, count in counts) + "</table>")


# ------------------------------------------------------------
# Efficiency curves
# ------------------------------------------------------------
def _mainstat_label(eff_id: int) -> str:
    return _rune_stat_parts(eff_id, 0)[0] + ("%" if EFFECT_ID_TO_MAINSTAT_KEY.get(eff_id, "").endswith("%") else "")


def _main_id(rune: Any) -> int:
    return int(rune.pri_eff[0] or 0) if rune.pri_eff else 0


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
        self.setViewportUpdateMode(QChartView.FullViewportUpdate)  # the names follow the lines
        self.setMinimumHeight(dp(250))  # flatter ones lose the numbers of their axis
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

    def drawForeground(self, painter: QPainter, _rect) -> None:  # noqa: N802
        """Every line has its name at its end."""
        axes = self.chart().axes(Qt.Horizontal)
        ends = []
        for name, line, items, _tooltip in self._entries:
            if items and axes:
                rank = max(1, min(len(items), int(axes[0].max())))
                ends.append((self.chart().mapToPosition(QPointF(rank, items[rank - 1][0]), line), line.pen().color(), name))
        painter.setRenderHint(QPainter.Antialiasing)
        font = QFont(self.font())
        font.setPointSizeF(10)
        font.setWeight(QFont.DemiBold)
        painter.setFont(font)
        height, below = painter.fontMetrics().height(), 0.0
        for end, colour, name in sorted(ends, key=lambda e: e[0].y()):
            painter.setPen(Qt.NoPen)
            painter.setBrush(colour)
            painter.drawEllipse(end, dp(4), dp(4))
            y = max(end.y() - height / 2, below)  # lines that end close together
            below = y + height
            painter.setPen(QColor(_theme.C["text"]))
            painter.drawText(QRectF(end.x() + dp(9), y, dp(120), height), Qt.AlignVCenter | Qt.AlignLeft, name)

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


class _CurveCard(_Card):
    """Efficiency by rank as curves."""

    def __init__(self, zoom_callback: Callable[[int], None]):
        super().__init__()
        self._zoom_callback = zoom_callback
        self._body = QVBoxLayout(self)
        self._body.setContentsMargins(dp(14), dp(10), dp(10), dp(6))
        self._body.setSpacing(dp(4))
        self.head = QHBoxLayout()
        self.head.setSpacing(dp(8))
        self.title, self.sub = _title_label(), _SubTitle()
        self.head.addWidget(self.title)
        self.head.addWidget(self.sub, 1)
        self._body.addLayout(self.head)
        self._view: QChartView | None = None

    def show_curves(self, title: str, curves: List[Tuple[str, str, Ranked, Callable]], bands: bool = False) -> None:
        """*curves*: (name, colour, items by rank, tooltip); *bands* fills the space between them."""
        c = _theme.C
        self.title.setText(title)
        chart = QChart()
        chart.setBackgroundVisible(False)
        chart.legend().hide()
        small = self.font()
        small.setPointSizeF(10)
        names = QFontMetrics(small)
        chart.setMargins(QMargins(0, dp(4), max(names.horizontalAdvance(curve[0]) for curve in curves) + dp(6), 0))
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
    _WIDE = 1310  # dp; below it the grid of the sets stands above the graphs instead of beside them

    def __init__(self, parent=None):
        super().__init__(parent)
        self._account: Optional[AccountData] = None
        self._runes: Ranked = []
        self._reach: List[Tuple[Any, float, float, float]] = []  # rune, efficiency now, Hero max, Legend max
        self._choice = (0, 0, 0)  # set id, slot, main stat; 0 = all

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
        self._body = QBoxLayout(QBoxLayout.LeftToRight, page)
        self._body.setContentsMargins(dp(4), dp(4), dp(8), dp(8))
        self._body.setSpacing(dp(12))

        def card(margins: Tuple[int, int, int, int]) -> Tuple[_Card, QVBoxLayout, QLabel, QLabel]:
            frame, title, sub = _Card(), _title_label(), _SubTitle()
            lay, head = QVBoxLayout(frame), QHBoxLayout()
            lay.setContentsMargins(*map(dp, margins))
            lay.setSpacing(dp(8))
            head.setSpacing(dp(10))
            head.addWidget(title)
            head.addWidget(sub, 1)
            lay.addLayout(head)
            return frame, lay, title, sub

        grid_card, lay, self._grid_title, self._grid_sub = card((14, 10, 12, 10))
        self._scale = _Scale()
        lay.itemAt(0).layout().addWidget(self._scale)
        self._grid = _SetGrid()
        self._grid.picked.connect(lambda set_id, slot: self._choose(set_id, slot, 0))
        lay.addWidget(self._grid, 1)
        self._body.addWidget(grid_card, 5)

        graphs = QGridLayout()
        graphs.setSpacing(dp(12))
        self._body.addLayout(graphs, 11)
        rune_card, lay, self._rune_title, _sub = card((14, 10, 14, 8))
        self._rune_average = _label()
        self._filter = _RuneFilter()
        lay.itemAt(0).layout().addWidget(self._rune_average)
        self._filter.changed.connect(self._choose)
        lay.addWidget(self._filter)
        self._histogram = _Histogram()
        lay.addWidget(self._histogram, 1)
        self._rune_curves = _CurveCard(self._change_top_n)
        self._artifact_curves = _CurveCard(self._change_top_n)
        self._artifact_average = _label()
        self._artifact_curves.head.addWidget(self._artifact_average)
        self._top_n = SegmentedChoice([(str(n), n) for n in (100, 400, 1000)] + [("", None)])
        self._top_n.setCurrentIndex(1)
        self._top_n.currentIndexChanged.connect(lambda _index: self._show_curves())
        self._rune_curves.head.addWidget(self._top_n)
        self._fastest = _FastestSets()
        for i, widget in enumerate((rune_card, self._fastest, self._artifact_curves, self._rune_curves)):
            graphs.addWidget(widget, i // 2, i % 2)
            graphs.setRowStretch(i // 2, 1)
            graphs.setColumnStretch(i % 2, 1)
        self.retranslate()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._body.setDirection(QBoxLayout.LeftToRight if self.width() >= dp(self._WIDE) else QBoxLayout.TopToBottom)

    # -- public API ------------------------------------
    def set_data(self, account: AccountData | None) -> None:
        self._account = account
        self._choice = (0, 0, 0)
        self._views.setCurrentIndex(0 if account is None else 1)
        if account is None:
            return

        def best_first(items) -> Ranked:
            return sorted(items, key=lambda item: -item[0])

        self._runes = best_first(ranked_rune_items(account.runes))
        self._reach = [(rune, eff, rune_efficiency_max(rune, "hero"), rune_efficiency_max(rune, "legend")) for eff, rune in self._runes]
        artifacts = best_first(ranked_artifact_items(account.artifacts))
        self._artifacts = [[item for item in artifacts if int(item[1].type_ or 0) == kind] for kind in (1, 2)]

        average = _average(artifacts)
        self._artifact_average.setText(f"Ø {average:.1f}%" if artifacts else "")
        self._artifact_average.setStyleSheet(f"font-size: 13pt; font-weight: 700; color: {eff_colour(average, ARTIFACT_TIERS).name()};")
        self._grid.set_runes(self._runes)
        self._fastest.set_runes([rune for _eff, rune in self._runes])
        self._choose(0, 0, 0)

    def retranslate(self) -> None:
        self._empty.setText(tr("overview.empty"))
        self._grid_title.setText(tr("overview.set_grid"))
        self._grid_sub.setText(tr("overview.set_grid_sub"))
        self._scale.updateGeometry()
        self._scale.update()
        self._rune_curves.title.setToolTip(tr("overview.potential_tip"))
        self._top_n._group.button(3).setText(tr("overview.all"))
        self.set_data(self._account)

    # -- which runes the graphs show -------------------
    def _choose(self, set_id: int, slot: int, main: int) -> None:
        def fits(rune, main_id: int) -> bool:
            return ((not set_id or int(rune.set_id or 0) == set_id) and (not slot or int(rune.slot_no or 0) == slot)
                    and (not main_id or _main_id(rune) == main_id))

        mains = Counter(_main_id(rune) for _eff, rune in self._runes if fits(rune, 0))
        self._choice = (set_id, slot, main if main in mains else 0)
        self._shown = [row for row in self._reach if fits(row[0], self._choice[2])]
        self._grid.select(set_id, slot)
        self._filter.show_choice(self._grid.sets, [eff_id for eff_id, _n in mains.most_common() if eff_id], self._choice)
        ranked = [(eff, rune) for rune, eff, _hero, _legend in self._shown]
        average = _average(ranked)
        self._rune_title.setText(tr("overview.rune_eff"))
        self._rune_average.setText(f"Ø {average:.1f}%" if ranked else "")
        self._rune_average.setStyleSheet(f"font-size: 13pt; font-weight: 700; color: {eff_colour(average).name()};")
        self._histogram.set_runes(self._runes, ranked)
        self._show_curves()

    # -- curves ----------------------------------------
    def _change_top_n(self, step: int) -> None:
        """Ctrl + mouse wheel over a chart: fewer or more ranks."""
        index = self._top_n.currentIndex() + (1 if step > 0 else -1)
        if 0 <= index < 4:
            self._top_n.setCurrentIndex(index)

    def _show_curves(self) -> None:
        top_n = self._top_n.currentData()
        set_id, slot, main = self._choice
        chosen = (SET_NAMES.get(set_id, f"Set {set_id}") if set_id else "", f"{tr('ui.slot')} {slot}" if slot else "",
                  _mainstat_label(main) if main else "")
        self._rune_curves.sub.setText(" · ".join(filter(None, chosen)))
        self._rune_curves.show_curves(tr("overview.potential"), [
            # every line has its own order: beside each other the runes would jump up and down
            (tr(name), colour, sorted(((row[i], row) for row in self._shown), key=lambda item: -item[0])[:top_n], _rune_curve_tooltip)
            for i, (name, colour) in enumerate((
                ("overview.series_current", _CURRENT), ("overview.series_hero_max", _HERO),
                ("overview.series_legend_max", _LEGEND)), start=1)
        ], bands=True)
        self._artifact_curves.show_curves(tr("overview.art_eff"), [
            (tr("artifact.attribute"), _ATTRIBUTE, self._artifacts[0][:top_n], _artifact_curve_tooltip),
            (tr("artifact.type"), _TYPE, self._artifacts[1][:top_n], _artifact_curve_tooltip),
        ])
