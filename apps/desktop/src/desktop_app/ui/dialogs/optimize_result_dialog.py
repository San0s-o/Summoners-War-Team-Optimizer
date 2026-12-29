"""Result of an optimization: the team before and after, then everything the chosen monster should wear."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

from desktop_app.domain.models import Artifact, Rune, projected_mainstat_value
from desktop_app.engine.efficiency import rune_efficiency
from desktop_app.engine.greedy_optimizer import GreedyUnitResult
from desktop_app.i18n import tr
from desktop_app.ui import artifact_optimization_widget as artifact_cards
from desktop_app.ui import rune_optimization_widget as rune_cards
from desktop_app.ui import theme as _theme
from desktop_app.ui.dialogs.monster_detail_dialog import header_style
from desktop_app.ui.dpi import dp
from desktop_app.ui.siege_cards_widget import (
    RuneStar, _artifact_stat_bonus, _card_stat_label, _main_stat_key, _relic_tooltip, _set_chips, _tile, lead_text,
    relic_icon,
)
from desktop_app.ui.widgets.card_grid import CardDelegate, CardGridView, CardStrip, draw_portrait, draw_text, eff_colour, font
from desktop_app.ui.widgets.chips import FlowLayout
from desktop_app.ui.widgets.close_button import _mix
from desktop_app.ui.widgets.def_board import pill_style
from desktop_app.ui.widgets.team_panel import STATS, _label, _number, label_style
from desktop_app.ui.widgets.unit_slot_card import element_colour

Gear = Dict[int, Dict[int, int]]  # unit id -> slot (rune) or type (artifact) -> item id


def _damage(stats: Dict[str, int]) -> int:
    """Average hit before the skill multiplier."""
    return round(stats["ATK"] * (1 + stats["CD"] * min(100, stats["CR"]) / 10000))


def _effective_hp(stats: Dict[str, int]) -> int:
    """Damage it takes to beat the monster, with the game's defense formula."""
    return round(stats["HP"] * (1140 + 3.5 * stats["DEF"]) / 1000)


@dataclass
class _Metric:
    label: str
    now: float
    before: Optional[float]
    text: Callable[[float], str]


@dataclass
class _Member:
    result: GreedyUnitResult
    name: str
    icon: QIcon
    colour: QColor
    leader: bool = False
    after: Dict[str, int] = field(default_factory=dict)
    before: Dict[str, int] = field(default_factory=dict)  # empty: wears nothing yet
    metrics: List[_Metric] = field(default_factory=list)


def _member_tooltip(row: _Member) -> str:
    if not row.result.ok:
        return row.result.message or tr("label.error")
    c = _theme.C
    lines = []
    for stat in STATS:
        now, old = row.after[stat], row.before.get(stat)
        cells = [_card_stat_label(stat), _number(stat, now)]
        if old is not None:
            colour = c["green"] if now > old else c["red"] if now < old else c["text_dim"]
            change = f"<span style='color:{colour}'>{_number(stat, now - old, '+' if now >= old else '')}</span>"
            cells = [cells[0], _number(stat, old), f"<b>{cells[1]}</b>", change]
        lines.append("<tr>" + "".join(
            f"<td align='{'right' if i else 'left'}' style='padding-right:14px'>{cell}</td>" for i, cell in enumerate(cells)) + "</tr>")
    return (f"<b>{row.name}</b><table cellspacing='0' cellpadding='1'>{''.join(lines)}</table>"
            f"<p style='color:{c['text_dim']}'>{tr('result.metrics_tip')}</p>")


class _MemberDelegate(CardDelegate):
    """One monster of the team: what it gains and loses at a glance."""

    def paint_card(self, p: QPainter, rect, row: _Member, hovered: bool, base: QFont) -> None:
        c = _theme.C
        chosen = self.parent().currentIndex().data(Qt.UserRole) is row
        frame = QRectF(rect).adjusted(1, 1, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(frame, dp(10), dp(10))
        fill = QLinearGradient(frame.topLeft(), frame.bottomRight())
        fill.setColorAt(0, _mix(QColor(c["card_bg"]), row.colour, 0.34 if chosen or hovered else 0.2))
        fill.setColorAt(1, QColor(c["card_bg"]))
        p.fillPath(path, fill)
        p.setPen(QPen(QColor(c["accent"] if chosen else c["border_hover"] if hovered else c["card_border"]), 2 if chosen else 1))
        p.drawPath(path)

        r = frame.adjusted(dp(12), dp(10), -dp(12), -dp(10))
        side = dp(64)
        portrait = QRectF(r.left(), r.top() + (r.height() - side) / 2, side, side)
        draw_portrait(p, portrait, row.icon)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(row.colour, 2))
        p.drawRoundedRect(portrait, dp(8), dp(8))

        x, w, y = r.left() + side + dp(12), r.width() - side - dp(12), r.top()
        text, dim = QColor(c["text"]), QColor(c["text_dim"])
        used = draw_text(p, QRectF(x, y, w - dp(64), dp(22)), row.name, font(base, 1.0, True), text)
        if row.leader:
            draw_text(p, QRectF(x + used + dp(8), y, dp(60), dp(22)), "LEADER", font(base, -3.5, True), QColor("#e8b33a"))
        y += dp(24)
        if not row.result.ok:
            draw_text(p, QRectF(x, y, w, dp(24)), tr("label.error"), font(base, 0.0, True), QColor(c["red"]))
            return
        cell = w / len(row.metrics)
        for i, metric in enumerate(row.metrics):
            left = x + i * cell
            draw_text(p, QRectF(left, y, cell, dp(16)), metric.label, font(base, -2.5), dim)
            draw_text(p, QRectF(left, y + dp(16), cell, dp(22)), metric.text(metric.now), font(base, 1.0, True), text)
            if metric.before is None:
                continue
            change = metric.now - metric.before
            shown = metric.text(abs(change))
            if shown == metric.text(0):
                draw_text(p, QRectF(left, y + dp(38), cell, dp(16)), "=", font(base, -2.0), dim)
                continue
            draw_text(p, QRectF(left, y + dp(38), cell, dp(16)), ("▲ " if change > 0 else "▼ ") + shown, font(base, -2.0, True),
                      QColor(c["green"] if change > 0 else c["red"]))


@dataclass
class _Slot:
    """One rune slot or artifact type of one side."""
    card: object = None  # empty slot without
    kept: bool = False


class _SlotDelegate(CardDelegate):
    """The known rune and artifact cards; what stays as it is steps back on both sides."""

    def __init__(self, view: CardGridView, card: CardDelegate, empty: str):
        super().__init__(view)
        self._card, self._empty = card, empty

    def paint_card(self, p: QPainter, rect, row: _Slot, hovered: bool, base: QFont) -> None:
        if row.card is not None:
            p.setOpacity(0.45 if row.kept and not hovered else 1.0)
            self._card.paint_card(p, rect, row.card, hovered, base)
            return
        p.setPen(QPen(QColor(_theme.C["border"]), 1, Qt.DashLine))
        p.drawRoundedRect(QRectF(rect).adjusted(1, 1, -1, -1), dp(10), dp(10))
        draw_text(p, QRectF(rect), self._empty, font(base), QColor(_theme.C["text_dim"]), Qt.AlignCenter)


class _GearPanel(QFrame):
    """All runes and artifacts of one side; both sides have every slot at the same place."""

    def __init__(self, title: str, colour: str, border: str, icon_fn: Callable[[int], QIcon], assets_dir: Path):
        super().__init__()
        c, self._assets_dir = _theme.C, assets_dir
        self.setObjectName("gearPanel")
        self.setStyleSheet(f"QFrame#gearPanel {{ background: {c['bg_mid']}; border: 1px solid {border}; border-radius: {dp(13)}px; }}")
        col = QVBoxLayout(self)
        col.setContentsMargins(dp(10), dp(8), dp(10), dp(10))
        col.setSpacing(dp(10))
        name = QWidget()  # title, efficiency, what is new; the chips follow in the same line if it is wide enough
        line = QHBoxLayout(name)
        line.setContentsMargins(0, 0, dp(10), 0)
        line.setSpacing(dp(10))
        heading = _label(title, "panelTitle")
        heading.setStyleSheet(f"color: {colour};")
        self._eff, self._note = QLabel(), _label("", "dim")
        self._eff.setToolTip(tr("card.eff_average"))
        for label in (heading, self._eff, self._note):
            line.addWidget(label)
        head = QWidget()
        self._head = FlowLayout(head, spacing=dp(6))
        self._head.addWidget(name)
        col.addWidget(head, 1)  # takes what the other side needs more, so that the slots stay level
        self._runes = CardStrip((3, 2, 1), dp(285), dp(244), lambda slot: _rune_tooltip(slot.card) if slot.card else "")
        self._runes.setItemDelegate(_SlotDelegate(
            self._runes, rune_cards._RuneCardDelegate(self._runes, icon_fn), tr("artifact.no_rune")))
        col.addWidget(self._runes)
        self._artifacts = CardStrip(
            (2, 1), dp(285), dp(248), lambda slot: artifact_cards._row_tooltip(slot.card) if slot.card else "")
        self._artifacts.setItemDelegate(_SlotDelegate(
            self._artifacts, artifact_cards._ArtifactCardDelegate(self._artifacts, icon_fn), tr("artifact.no_artifact")))
        col.addWidget(self._artifacts)

    def show_gear(self, runes: Dict[int, Rune], efficiency: float, note: str, relic: Optional[QLabel]) -> None:
        self._eff.setText(f"{efficiency:.1f}%" if runes else "")
        self._eff.setStyleSheet(f"font-size: 13pt; font-weight: 700; color: {eff_colour(efficiency).name()};")
        self._note.setText(note)
        while self._head.count() > 1:
            old = self._head.takeAt(1).widget()
            old.hide()
            old.deleteLater()
        for chip in _set_chips(list(runes.values()), self._assets_dir):
            chip.text_label.setVisible(bool(chip.property("active")))  # incomplete sets: icon and tooltip only
            self._head.addWidget(chip)
        for slot in (2, 4, 6):
            if slot in runes:
                chip = QLabel(f"<span style='color:{_theme.C['text_dim']}'>{slot}</span>&nbsp; {_main_stat_key(runes[slot])}")
                chip.setObjectName("mainChip")
                self._head.addWidget(chip)
        if relic is not None:
            self._head.addWidget(relic)

    def set_slots(self, runes: List[_Slot], artifacts: List[_Slot]) -> None:
        self._runes.set_rows(runes)
        self._artifacts.set_rows(artifacts)


def _rune_card(rune: Rune) -> rune_cards._RuneRow:
    card = rune_cards._build_row(rune, "")
    if 12 <= int(rune.upgrade_curr or 0) < 15:  # counts as +15
        card.level = f"+{rune.upgrade_curr}→15"
        card.main = rune_cards._stat_text(rune.pri_eff[0], projected_mainstat_value(rune))
    return card


def _rune_tooltip(card: rune_cards._RuneRow) -> str:
    html = rune_cards._row_tooltip(card)
    if card.level:
        level, now = card.rune.upgrade_curr, rune_cards._stat_text(*card.rune.pri_eff[:2])
        html += f"<p>{tr('result.rune_projected', level=level, projected=card.main, current=now)}</p>"
    return html


class _StatTable(QFrame):
    """Old value | stat | new value | change."""

    def __init__(self):
        super().__init__()
        c = _theme.C
        self.setObjectName("statTable")
        self.setStyleSheet(
            f"QFrame#statTable {{ background: {c['bg_input']}; border-radius: {dp(10)}px; }}"
            f"QLabel#old {{ color: {c['text_dim']}; font-size: 13pt; }}"
            f"QLabel#stat {{ color: {c['stat_key_color']}; font-size: 11pt; }}"
            f"QLabel#new {{ font-size: 14pt; font-weight: 700; }}"
            f"QLabel#change {{ font-size: 12pt; font-weight: 700; }}"
        )
        grid = QGridLayout(self)
        grid.setContentsMargins(dp(16), dp(8), dp(16), dp(8))
        grid.setHorizontalSpacing(dp(12))
        grid.setVerticalSpacing(dp(1))
        self._rows: Dict[str, Tuple[QLabel, QLabel, QLabel]] = {}
        for i, stat in enumerate(STATS):
            old, new = _label("", "old", Qt.AlignRight), _label("", "new")
            change = _label("", "change", Qt.AlignRight)
            for column, label in enumerate((old, _label(_card_stat_label(stat), "stat", Qt.AlignHCenter), new, change)):
                label.setMinimumWidth(dp(76))
                grid.addWidget(label, i, column)
            self._rows[stat] = (old, new, change)

    def set_value(self, stat: str, old: Optional[int], new: int, tooltip: str) -> None:
        c, labels = _theme.C, self._rows[stat]
        change = 0 if old is None else new - old
        labels[0].setText("–" if old is None else _number(stat, old))
        labels[1].setText(_number(stat, new))
        labels[2].setText(_number(stat, change, "+" if change > 0 else "") if change else "" if old is None else "=")
        labels[2].setStyleSheet(f"color: {c['green'] if change > 0 else c['red'] if change else c['text_dim']};")
        for label in labels[1:]:
            label.setToolTip(tooltip)


class OptimizeResultDialog(QDialog):
    """*window* is the main window: it knows the account, the stats and the leader skill of the shown mode."""

    def __init__(
        self,
        window: QWidget,
        title: str,
        summary: str,
        results: List[GreedyUnitResult],
        before_runes: Optional[Gear] = None,
        before_artifacts: Optional[Gear] = None,
        rune_owner: Optional[Dict[int, int]] = None,
        artifact_owner: Optional[Dict[int, int]] = None,
        leader_uid_fn: Callable[[List[int]], int] = lambda ids: ids[0],
        unit_team_index: Optional[Dict[int, int]] = None,
        unit_display_order: Optional[Dict[int, int]] = None,
        team_header_by_index: Optional[Dict[int, str]] = None,
        group_size: int = 3,
    ):
        super().__init__(window)
        self._window, self._account = window, window.account
        self._runes_by_id: Dict[int, Rune] = {r.rune_id: r for r in self._account.runes}
        self._artifacts_by_id: Dict[int, Artifact] = {int(a.artifact_id): a for a in self._account.artifacts}
        self._before_runes, self._before_artifacts = before_runes or {}, before_artifacts or {}
        self._rune_owner, self._artifact_owner = rune_owner or {}, artifact_owner or {}
        self._leader_uid_fn = leader_uid_fn
        self._teams = self._grouped(results, unit_team_index or {}, unit_display_order or {}, max(1, int(group_size)))
        self._team_ids: List[int] = []
        self.saved = False

        self.setWindowFlags(self.windowFlags() | Qt.WindowMaximizeButtonHint | Qt.WindowMinimizeButtonHint)
        self.setWindowTitle(title)
        self.setMinimumSize(dp(800), dp(500))
        self.setWindowState(Qt.WindowMaximized)
        self.setStyleSheet(label_style() + f"QLabel#resultTitle {{ font-size: 18pt; font-weight: 700; }}"
                                           f"QLabel#resultError {{ color: {_theme.C['red']}; font-weight: 700; }}")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(dp(20), dp(14), dp(20), dp(12))
        outer.setSpacing(dp(12))
        first_line, _, details = summary.strip().partition("\n")
        head = QHBoxLayout()
        head.setSpacing(dp(12))
        outer.addLayout(head)
        head.addWidget(_label(title, "resultTitle"))
        self.team_picker = QComboBox()
        self.team_picker.setAccessibleName(tr("label.team"))
        for index in self._teams:
            self.team_picker.addItem((team_header_by_index or {}).get(index, f"{tr('label.team')} {index + 1}"), index)
        self.team_picker.setVisible(len(self._teams) > 1)
        head.addWidget(self.team_picker)
        self._lead = QLabel()
        self._lead.setStyleSheet(pill_style(_theme.C["orange"]))
        head.addWidget(self._lead, 0, Qt.AlignVCenter)
        summary_label = _label(first_line, "dim")
        summary_label.setWordWrap(True)
        head.addWidget(summary_label, 1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll, 1)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(0, 0, dp(4), 0)
        root.setSpacing(dp(12))
        scroll.setWidget(content)
        if details.strip():
            run_details = _label(details.strip(), "dim")
            run_details.setWordWrap(True)
            run_details.setTextInteractionFlags(Qt.TextSelectableByMouse)
            run_details.hide()
            root.addWidget(run_details)
            toggle = QPushButton(tr("result.run_details"))
            toggle.setProperty("ghost", True)
            toggle.setCheckable(True)
            toggle.toggled.connect(run_details.setVisible)
            head.addWidget(toggle)

        largest = max((len(team) for team in self._teams.values()), default=1)
        self.members = CardStrip(tuple(range(largest, 0, -1)), dp(350), dp(104), _member_tooltip)
        self.members.setItemDelegate(_MemberDelegate(self.members))
        self.members.setSelectionMode(QAbstractItemView.SingleSelection)
        self.members.setAccessibleName(tr("label.team"))
        self.members.viewport().setCursor(Qt.PointingHandCursor)
        self.members.selectionModel().currentChanged.connect(lambda index, _old: self._show_member(index.data(Qt.UserRole)))
        root.addWidget(self.members)

        self._error = _label("" if self._teams else tr("dlg.no_result"), "resultError")
        self._error.setWordWrap(True)
        root.addWidget(self._error)
        self._sheet = QWidget()
        sheet = QVBoxLayout(self._sheet)
        sheet.setContentsMargins(0, 0, 0, 0)
        sheet.setSpacing(dp(12))
        root.addWidget(self._sheet)
        sheet.addWidget(self._build_header())
        c, icons, assets = _theme.C, window._unit_icon_for_unit_id, Path(window.assets_dir)
        self._old_gear = _GearPanel(tr("header.before"), c["text_dim"], c["card_border"], icons, assets)
        self._new_gear = _GearPanel(tr("header.after"), c["accent"], c["accent"], icons, assets)
        halves = QHBoxLayout()
        halves.setSpacing(dp(16))
        halves.addWidget(self._old_gear, 1)
        halves.addWidget(self._new_gear, 1)
        sheet.addLayout(halves)
        root.addStretch(1)

        buttons = QHBoxLayout()
        outer.addLayout(buttons)
        self.btn_save = QPushButton(tr("btn.save"))
        self.btn_save.setProperty("primary", True)
        self.btn_save.clicked.connect(self._on_save)
        buttons.addWidget(self.btn_save)
        buttons.addStretch(1)
        close = QPushButton(tr("btn.close"))
        close.clicked.connect(self.reject)
        buttons.addWidget(close)

        self.team_picker.currentIndexChanged.connect(self._show_team)
        self._show_team()

    @staticmethod
    def _grouped(results: List[GreedyUnitResult], team_of: Dict[int, int], order: Dict[int, int],
                 group_size: int) -> Dict[int, List[GreedyUnitResult]]:
        teams: Dict[int, List[GreedyUnitResult]] = {}
        for i, result in enumerate(results):
            teams.setdefault(team_of.get(int(result.unit_id), 0) if team_of else i // group_size, []).append(result)
        if team_of:
            for team in teams.values():
                team.sort(key=lambda r: order.get(int(r.unit_id), 10000))
        return dict(sorted(teams.items()))

    # ── the chosen monster ───────────────────────────────────
    def _build_header(self) -> QFrame:
        self._header = QFrame()
        self._header.setObjectName("detailHeader")
        head = QHBoxLayout(self._header)
        head.setContentsMargins(dp(18), dp(12), dp(18), dp(12))
        assets = Path(self._window.assets_dir)
        self._old_star, self._new_star = RuneStar(assets, {}, 184), RuneStar(assets, {}, 184)
        self._table = _StatTable()
        for widget in (self._old_star, self._table, self._new_star):  # each star above its half
            head.addStretch(1)
            head.addWidget(widget, 0, Qt.AlignVCenter)
        head.addStretch(1)
        return self._header

    def _show_team(self, _index: int = 0) -> None:
        team = self._teams.get(self.team_picker.currentData(), [])
        self._team_ids = ids = [int(r.unit_id) for r in team]
        lead = self._window._team_leader_skill(ids) if ids else None
        leader = self._leader_uid_fn(ids) if lead else 0
        self._lead.setVisible(lead is not None)
        self._lead.setText(lead_text(lead) if lead else "")
        after = ({r.unit_id: r.runes_by_slot or {} for r in team}, {r.unit_id: r.artifacts_by_type or {} for r in team})
        rows = [self._member(r, r.unit_id == leader, after) for r in team]
        self.members.set_rows(rows)
        if rows:
            self.members.setCurrentIndex(self.members.model().index(0, 0))
        else:
            self._show_member(None)

    def _member(self, result: GreedyUnitResult, leader: bool, after: Tuple[Gear, Gear]) -> _Member:
        uid = int(result.unit_id)
        unit = self._account.units_by_id.get(uid)
        element = self._window.monster_db.element_for(unit.unit_master_id) if unit else ""
        row = _Member(result, self._window._monster_name_for_unit_id(uid) or str(uid),
                      self._window._unit_icon_for_unit_id(uid), element_colour(element), leader)
        if not result.ok:
            return row
        row.after = self._window._unit_final_stats_values(uid, self._team_ids, *after)
        old_eff = None
        if self._before_runes.get(uid):
            row.before = self._window._unit_final_stats_values(uid, self._team_ids, self._before_runes, self._before_artifacts)
            old_eff = self._efficiency(self._before_runes[uid])

        def metric(label: str, value: Callable[[Dict[str, int]], int], text: Callable[[float], str]) -> _Metric:
            return _Metric(label, value(row.after), value(row.before) if row.before else None, text)

        row.metrics = [
            metric(_card_stat_label("SPD"), lambda s: s["SPD"], lambda v: _number("SPD", round(v))),
            metric(tr("result.damage"), _damage, lambda v: _number("ATK", round(v))),
            metric(tr("result.ehp"), _effective_hp, lambda v: f"{v / 1000:.0f}k"),
            _Metric(tr("card.eff"), self._efficiency(result.runes_by_slot or {}), old_eff, lambda v: f"{v:.0f}%"),
        ]
        return row

    def _efficiency(self, rune_by_slot: Dict[int, int]) -> float:
        values = [rune_efficiency(self._runes_by_id[i]) for i in rune_by_slot.values() if i in self._runes_by_id]
        return sum(values) / len(values) if values else 0.0

    def _show_member(self, row: Optional[_Member]) -> None:
        ok = row is not None and row.result.ok
        self._sheet.setVisible(ok)
        self._error.setVisible(not ok)
        if not ok:
            if row is not None:
                self._error.setText(f"{row.name}: {row.result.message or tr('label.error')}")
            return
        uid = int(row.result.unit_id)
        runes = self._worn(row.result.runes_by_slot, self._runes_by_id)
        artifacts = self._worn(row.result.artifacts_by_type, self._artifacts_by_id)
        old_runes = self._worn(self._before_runes.get(uid), self._runes_by_id)
        old_artifacts = self._worn(self._before_artifacts.get(uid), self._artifacts_by_id)

        self._header.setStyleSheet(header_style(row.colour))
        kept_runes = {r.rune_id for r in old_runes.values()}
        kept_artifacts = {a.artifact_id for a in old_artifacts.values()}
        new_runes = sum(r.rune_id not in kept_runes for r in runes.values())
        new_artifacts = sum(a.artifact_id not in kept_artifacts for a in artifacts.values())
        changes = tr("result.changes", runes=new_runes, artifacts=new_artifacts) if new_runes or new_artifacts else tr("result.no_changes")
        sides = ((self._old_star, self._old_gear, old_runes, "", row.before), (self._new_star, self._new_gear, runes, changes, row.after))
        for star, panel, worn, note, stats in sides:
            relic = self._account.unit_relics.get(uid)
            tile = _tile(relic_icon(relic), _relic_tooltip(relic, stats), _theme.C["border"], icon_px=28, side_dp=34) \
                if relic is not None and stats else None
            efficiency = self._efficiency({slot: rune.rune_id for slot, rune in worn.items()})
            star.set_runes(worn)
            panel.show_gear(worn, efficiency, note, tile)

        base = self._window._unit_base_stats(uid)
        parts = [
            (tr("header.base"), base),
            (tr("ui.artifacts_title"), _artifact_stat_bonus(list(artifacts.values()))),
            (tr("header.totem"), self._window._unit_totem_bonus(uid)),
            (tr("header.leader"), self._window._unit_leader_bonus(uid, self._team_ids)),
        ]
        for stat in STATS:
            total = row.after[stat]
            shares = [(label, bonus.get(stat, 0)) for label, bonus in parts]
            shares.insert(1, (tr("header.runes"), total - sum(value for _label_text, value in shares)))
            self._table.set_value(stat, row.before.get(stat), total, "<table cellspacing='0' cellpadding='1'>" + "".join(
                f"<tr><td style='padding-right:14px'>{label}</td><td align='right'>{_number(stat, value, '+' if i else '')}</td></tr>"
                for i, (label, value) in enumerate(shares) if value) + "</table>")

        rune_slots = [self._compare(old_runes.get(slot), runes.get(slot), _rune_card, uid, self._rune_owner) for slot in range(1, 7)]
        artifact_slots = [
            self._compare(old_artifacts.get(kind), artifacts.get(kind), lambda art: artifact_cards._build_row(art, ""),
                          uid, self._artifact_owner)
            for kind in (1, 2)]
        for side, panel in enumerate((self._old_gear, self._new_gear)):
            panel.set_slots([pair[side] for pair in rune_slots], [pair[side] for pair in artifact_slots])

    def _compare(self, old_item, new_item, build: Callable, uid: int, owner_of: Dict[int, int]) -> Tuple[_Slot, _Slot]:
        """The same slot before and after. The new card says whom to take the item from and what it gains."""
        old, new = (build(item) if item is not None else None for item in (old_item, new_item))
        kept = new is not None and new_item == old_item
        if new is not None:
            item_id = new_item.rune_id if isinstance(new_item, Rune) else new_item.artifact_id
            owner = owner_of.get(item_id) or new.monster_uid
            new.monster_uid = uid if kept else owner
            new.monster = tr("result.stays") if kept else self._window._monster_name_for_unit_id(owner) if owner else ""
            new.change = new.eff - old.eff if old is not None and not kept else None
        if old is not None:
            old.monster_uid = 0
            for sub in old.subs if isinstance(old_item, Rune) else ():
                sub.plan = dict.fromkeys(sub.plan, "")  # nobody grinds the rune that comes off
        return _Slot(old, kept), _Slot(new, kept)

    @staticmethod
    def _worn(gear: Optional[Dict[int, int]], items: Dict[int, object]) -> Dict[int, object]:
        return {int(slot): items[item] for slot, item in (gear or {}).items() if item in items}

    def _on_save(self) -> None:
        self.saved = True
        self.btn_save.setEnabled(False)
        self.btn_save.setText(tr("btn.saved"))
