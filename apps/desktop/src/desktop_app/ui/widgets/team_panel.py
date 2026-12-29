"""One team as a foldable panel: a one-line overview per monster, all details once opened."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from desktop_app.domain.models import Rune
from desktop_app.domain.presets import SET_NAMES
from desktop_app.engine.efficiency import rune_efficiency
from desktop_app.i18n import tr
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.siege_cards_widget import (
    _artifact_quality_tier, _artifact_rich_tooltip, _artifact_type_icon, _card_stat_label, _leader_badge,
    _main_stat_key, _relic_tooltip, _rune_stat_parts, _set_chips, _skill_tile, _tile, RuneStar, relic_icon, rune_icon,
)
from desktop_app.ui.widgets.card_grid import eff_colour
from desktop_app.ui.widgets.chips import FlowLayout
from desktop_app.ui.widgets.close_button import _mix
from desktop_app.ui.widgets.def_board import pill_style
from desktop_app.ui.widgets.unit_slot_card import _Portrait, element_colour

_PERCENT = {"CR", "CD", "RES", "ACC"}


def _number(stat: str, value: int, sign: str = "") -> str:
    return f"{sign}{value:,}{'%' if stat in _PERCENT else ''}".replace(",", ".")


def _label(text: str, name: str = "", align: Qt.AlignmentFlag = Qt.AlignLeft) -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setObjectName(name)
    label.setAlignment(align | Qt.AlignVCenter)
    return label


STATS = ("HP", "ATK", "DEF", "SPD", "CR", "CD", "RES", "ACC")


def label_style() -> str:
    """Texts, set chips and stat tiles as in the team panels."""
    c = _theme.C
    return (
        f"QLabel#panelTitle {{ font-size: 14pt; font-weight: 700; }}"
        f"QLabel#monsterName {{ font-size: 13.5pt; font-weight: 700; }}"
        f"QLabel#bigValue {{ font-size: 13.5pt; font-weight: 700; }}"
        f"QLabel#dim {{ color: {c['text_dim']}; }}"
        f"QLabel#dimSmall {{ color: {c['text_dim']}; font-size: 9.5pt; }}"
        f"QLabel#bold {{ font-weight: 700; }}"
        f"QFrame#setChip {{ background: transparent; border: none; }}"
        f"QFrame#setChip QLabel {{ font-weight: 600; font-size: 10.5pt; }}"
        f"QFrame#setChip[active=\"false\"] QLabel {{ color: {c['text_disabled']}; }}"
        f"QLabel#mainChip {{ background: {c['bg_input']}; border-radius: {dp(6)}px; padding: {dp(2)}px {dp(8)}px;"
        f" font-weight: 600; font-size: 10.5pt; }}"
        f"QFrame#statTile {{ background: {c['bg_input']}; border: 1px solid {c['bg_input']}; border-radius: {dp(8)}px; }}"
        f"QFrame#spdTile {{ background: {c['accent_bg']}; border: 1px solid {c['accent']}; border-radius: {dp(8)}px; }}"
        f"QLabel#statKey {{ color: {c['stat_key_color']}; font-size: 9.5pt; }}"
        f"QLabel#statTotal {{ font-size: 13pt; font-weight: 700; }}"
        f"QLabel#statBonus {{ color: {c['stat_bonus_color']}; font-size: 9.5pt; }}"
    )


class StatTile(QFrame):
    """One stat: total, and what runes and artifacts add to the base value or how it differs from what is worn now."""

    def __init__(self, stat: str):
        super().__init__()
        self._stat = stat
        self.setObjectName("spdTile" if stat == "SPD" else "statTile")
        grid = QGridLayout(self)
        grid.setContentsMargins(dp(7), dp(5), dp(7), dp(5))
        grid.setHorizontalSpacing(dp(4))
        grid.setVerticalSpacing(0)
        self._total, self._bonus = _label("", "statTotal"), _label("", "statBonus", Qt.AlignRight)
        grid.addWidget(_label(_card_stat_label(stat), "statKey"), 0, 0)
        grid.addWidget(self._bonus, 0, 1)
        grid.addWidget(self._total, 1, 0, 1, 2)

    def set_value(self, total: int, base: int) -> None:
        self._total.setText(_number(self._stat, total))
        self._bonus.setText(_number(self._stat, total - base, "+"))

    def set_change(self, total: int, worn: Optional[int]) -> None:
        """Compared with the gear worn now; None: the monster wears nothing."""
        self._total.setText(_number(self._stat, total))
        diff = total - worn if worn is not None else 0
        self._bonus.setText(_number(self._stat, abs(diff), "▲ " if diff > 0 else "▼ ") if diff else "")
        self._bonus.setStyleSheet(f"color: {_theme.C['green' if diff > 0 else 'red']};")
        self.setToolTip(tr("card.worn_now", value=_number(self._stat, worn)) if worn is not None else "")


def _shown_values(stats: Dict[str, Dict[str, int]], relic) -> Dict[bool, Dict[str, int]]:
    """Values as in the monster profile (False) and in battle (True)."""
    battle = {k: int(v.get("battle", 0)) for k, v in stats.items()}
    # the relic's unique effect only counts from battle start on
    bonus = relic.unique_stat_bonus({k: int(v.get("base", 0)) for k, v in stats.items()}, battle) if relic is not None else {}
    return {
        False: {k: int(v.get("total", 0)) for k, v in stats.items()},
        True: {k: v + int(bonus.get(k, 0)) for k, v in battle.items()},
    }


class _MonsterColumn(QFrame):
    def __init__(self, data: tuple, assets_dir: Path, skills: list, leader: bool,
                 before: Optional[Dict[int, Dict[str, Dict[str, int]]]] = None, *, show_runes: bool = False):
        super().__init__()
        self.unit, self.name, element, self.icon, self.runes, self.artifacts, self._stats, self.relic = data
        self.accent = element_colour(element)
        self._assets_dir, self._skills, self._leader = assets_dir, skills, leader
        self._show_runes = show_runes
        self._battle = False
        self._shape: Optional[tuple] = None
        self._width = 0
        self._detail: Optional[QWidget] = None
        self.efficiency = sum(rune_efficiency(r) for r in self.runes) / len(self.runes) if self.runes else 0.0
        self._battle_stats = {k: int(v.get("battle", 0)) for k, v in self._stats.items()}
        self._values = _shown_values(self._stats, self.relic)
        worn = (before or {}).get(int(self.unit.unit_id))
        self._compares = before is not None
        self._worn_values = _shown_values(worn, self.relic) if worn else None

        root = QVBoxLayout(self)
        root.setContentsMargins(dp(14), dp(11), dp(14), dp(12))
        root.setSpacing(0)
        self._compact = self._build_compact()
        root.addWidget(self._compact)

    def value(self, stat: str) -> int:
        return self._values[self._battle].get(stat, 0)

    def battle_speed(self) -> int:
        return self._values[True].get("SPD", 0)

    def set_battle(self, battle: bool) -> None:
        self._battle = battle
        self._refresh_values()

    def set_expanded(self, expanded: bool) -> None:
        if expanded and self._detail is None:
            self._detail = self._build_detail()
            self.layout().addWidget(self._detail)
            self._shape = None
            self._refresh_values()
        self._compact.setVisible(not expanded)
        if self._detail is not None:
            self._detail.setVisible(expanded)
        self.arrange(self._width)

    def _refresh_values(self) -> None:
        for stat in ("SPD", "HP"):
            self._compact_values[stat].setText(_number(stat, self.value(stat)))
        if self._detail is not None:
            for stat, tile in zip(STATS, self._tiles):
                if self._compares:
                    tile.set_change(self.value(stat), self._worn_values[self._battle].get(stat, 0) if self._worn_values else None)
                    continue
                tile.set_value(self.value(stat), int(self._stats.get(stat, {}).get("base", 0)))

    def _sets(self) -> List[QFrame]:
        chips = _set_chips(self.runes, self._assets_dir)
        for chip in chips:
            chip.layout().setContentsMargins(0, dp(2), dp(4), dp(2))  # no frame here: line up with the name
        return chips

    def _fit_compact_sets(self) -> None:
        """Keep as many set names as fit; the icon and its tooltip always stay."""
        cells = [box for box in self._value_boxes.values() if not box.isHidden()]
        room = self._width - dp(28 + 62) - sum(max(b.minimumWidth(), b.sizeHint().width()) + dp(13) for b in cells) - dp(13)
        for chip in self._compact_sets:
            chip.text_label.setVisible(True)
        for chip in reversed(self._compact_sets):
            if sum(c.sizeHint().width() + dp(4) for c in self._compact_sets) <= room:
                break
            chip.text_label.setVisible(False)
            chip.layout().activate()

    def _name_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(dp(7))
        row.addWidget(_label(self.name, "monsterName"))
        if self._leader:
            row.addWidget(_leader_badge(), 0, Qt.AlignVCenter)
        row.addStretch(1)
        return row

    def _build_compact(self) -> QWidget:
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(dp(13))
        portrait = _Portrait()
        portrait.setFixedSize(dp(62), dp(62))
        portrait.set_unit(self.icon, self.accent)
        row.addWidget(portrait)
        text = QVBoxLayout()
        text.setSpacing(dp(4))
        text.addStretch(1)
        text.addLayout(self._name_row())
        sets = QHBoxLayout()
        sets.setSpacing(dp(4))
        self._compact_sets = self._sets()
        for chip in self._compact_sets:
            sets.addWidget(chip)
        sets.addStretch(1)
        text.addLayout(sets)
        text.addStretch(1)
        row.addLayout(text, 1)
        self._compact_values: Dict[str, QLabel] = {}
        self._value_boxes: Dict[str, QWidget] = {}
        for stat, title in (("SPD", _card_stat_label("SPD")), ("HP", _card_stat_label("HP")), ("EFF", tr("card.eff"))):
            cell = QWidget()
            col = QVBoxLayout(cell)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(0)
            self._compact_values[stat] = _label("", "bigValue", Qt.AlignHCenter)
            col.addStretch(1)
            col.addWidget(self._compact_values[stat])
            col.addWidget(_label(title, "dimSmall", Qt.AlignHCenter))
            col.addStretch(1)
            row.addWidget(cell)
            self._value_boxes[stat] = cell
        eff = self._compact_values["EFF"]
        eff.setText(f"{self.efficiency:.0f}%" if self.runes else "–")
        eff.setStyleSheet(f"color: {eff_colour(self.efficiency).name()};")
        return box

    def _build_detail(self) -> QWidget:
        box = QWidget()
        col = QVBoxLayout(box)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(dp(11))
        rune_by_slot = {int(r.slot_no or 0): r for r in self.runes}

        self._top = QGridLayout()
        self._top.setHorizontalSpacing(dp(16))
        self._top.setVerticalSpacing(dp(8))
        self._top.setColumnStretch(1, 1)
        self._star = RuneStar(self._assets_dir, rune_by_slot, 172)
        self._info = QWidget()
        info = QVBoxLayout(self._info)
        info.setContentsMargins(0, 0, 0, 0)
        info.setSpacing(dp(7))
        head = QHBoxLayout()
        head.setSpacing(dp(10))
        portrait = _Portrait()
        portrait.setCursor(Qt.ArrowCursor)
        portrait.setFixedSize(dp(60), dp(60))
        portrait.set_unit(self.icon, self.accent)
        head.addWidget(portrait)
        title = QVBoxLayout()
        title.setSpacing(dp(5))
        title.addLayout(self._name_row())
        skills = QHBoxLayout()
        skills.setSpacing(dp(6))
        for skill in self._skills:
            skills.addWidget(_skill_tile(*skill))
        skills.addStretch(1)
        title.addLayout(skills)
        head.addLayout(title, 1)
        info.addLayout(head)
        sets_box = QWidget()
        sets = FlowLayout(sets_box, spacing=dp(6))
        for chip in self._sets():
            chip.text_label.setVisible(bool(chip.property("active")))  # incomplete sets: icon and tooltip only
            sets.addWidget(chip)
        info.addWidget(sets_box)
        mains = QHBoxLayout()
        mains.setSpacing(dp(7))
        for slot in (2, 4, 6):
            if slot in rune_by_slot:
                chip = QLabel(f"<span style='color:{_theme.C['text_dim']}'>{slot}</span>&nbsp; {_main_stat_key(rune_by_slot[slot])}")
                chip.setObjectName("mainChip")
                mains.addWidget(chip)
        mains.addStretch(1)
        info.addLayout(mains)
        info.addLayout(self._equipment())
        info.addStretch(1)
        col.addLayout(self._top)

        self._tiles = [StatTile(stat) for stat in STATS]
        self._tile_grid = QGridLayout()
        self._tile_grid.setSpacing(dp(6))
        col.addLayout(self._tile_grid)

        if self._show_runes and rune_by_slot:
            col.addWidget(self._rune_list(rune_by_slot))
        col.addStretch(1)
        return box

    def _rune_list(self, runes: dict[int, Rune]) -> QWidget:
        c = _theme.C
        box = QWidget()
        box.setObjectName("monsterRunes")
        box.setStyleSheet(
            f"QPushButton#runeSlot {{ background: {c['bg_input']}; font-size: 10pt;"
            f" min-height: {dp(34)}px; padding: {dp(4)}px {dp(7)}px; text-align: left; }}"
            f"QPushButton#runeSlot:hover, QPushButton#runeSlot:focus {{"
            f" background: {c['bg_mid']}; border-color: {c['accent']}; }}"
        )
        stack = QVBoxLayout(box)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(dp(5))
        stack.addWidget(_label(tr("header.runes"), "dimSmall"))
        row = FlowLayout(spacing=dp(6))
        stack.addLayout(row)
        for slot, rune in sorted(runes.items()):
            set_name = SET_NAMES.get(rune.set_id, "?")
            stat, value = _rune_stat_parts(*rune.pri_eff)
            button = QPushButton(f"{slot} · {set_name}\n{stat} {value}")
            button.setObjectName("runeSlot")
            button.setAccessibleName(f"{tr('ui.slot')} {slot}, {set_name}, {stat} {value}")
            button.setIcon(rune_icon(rune, str(self._assets_dir)))
            button.setIconSize(QSize(dp(26), dp(26)))
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(
                lambda _checked=False, s=slot, b=button: self._star.show_rune_details(s, b.mapToGlobal(b.rect().bottomLeft()))
            )
            row.addWidget(button)
        return box

    def _equipment(self) -> QHBoxLayout:
        """Artifacts and relic as icons; what they do is in the tooltip, like for the runes."""
        border = _theme.C["border"]
        by_type = {int(a.type_ or 0): a for a in self.artifacts}
        row = QHBoxLayout()
        row.setSpacing(dp(6))
        for kind in (1, 2):
            art = by_type.get(kind)
            icon = _artifact_type_icon(kind, _artifact_quality_tier(art), art=art) if art else QIcon()
            row.addWidget(_tile(icon, _artifact_rich_tooltip(art) if art else tr("artifact.no_artifact"), border))
        if self.relic is not None:
            row.addWidget(_tile(relic_icon(self.relic), _relic_tooltip(self.relic, self._battle_stats), border))
        else:
            row.addWidget(_tile(QIcon(), tr("card.no_relic"), border))
        row.addStretch(1)
        return row

    def arrange(self, width: int) -> None:
        """Fit the column: narrow ones put the rune star on top and two stats in a row."""
        self._width = width
        stacked, roomy = width < dp(420), width >= dp(520)
        self._value_boxes["HP"].setVisible(not stacked)
        self._fit_compact_sets()
        shape = (stacked, roomy, self._detail is not None)
        if shape == self._shape:
            return
        self._shape = shape
        for box in self._value_boxes.values():
            box.setMinimumWidth(dp(62 if roomy else 50))
        if self._detail is None:
            return
        for w in (self._star, self._info):
            self._top.removeWidget(w)
        self._top.addWidget(self._star, 0, 0, 1, 2 if stacked else 1, Qt.AlignHCenter if stacked else Qt.AlignTop)
        self._top.addWidget(self._info, *((1, 0, 1, 2) if stacked else (0, 1)))
        for tile in self._tiles:
            self._tile_grid.removeWidget(tile)
        for i, tile in enumerate(self._tiles):
            self._tile_grid.addWidget(tile, *divmod(i, 2 if stacked else 4))
        for i in range(4):
            self._tile_grid.setColumnStretch(i, 1 if i < (2 if stacked else 4) else 0)


class TeamPanel(QFrame):
    toggled = Signal()

    def __init__(self, title: str, units: List[tuple], assets_dir: Path, lead: str = "", leader_uid: int = 0,
                 skills_by_uid: Optional[Dict[int, list]] = None, expanded: bool = False, battle: bool = False,
                 before: Optional[Dict[int, Dict[str, Dict[str, int]]]] = None, *, show_runes: bool = False):
        super().__init__()
        self.setObjectName("teamPanel")
        self.expanded = False
        c = _theme.C
        self.setStyleSheet(
            f"QFrame#teamPanel {{ background: {c['bg_mid']}; border: 1px solid {c['border']}; border-radius: {dp(13)}px; }}"
            + label_style() +
            f"QPushButton#fold {{ background: transparent; border: none; color: {c['text_dim']}; padding: 0; font-size: 13pt;"
            f" min-width: {dp(28)}px; min-height: {dp(28)}px; border-radius: {dp(14)}px; }}"
            f"QPushButton#fold:hover, QPushButton#fold:focus {{ background: {c['card_bg']}; color: {c['text']}; }}"
        )
        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)
        self._head = QWidget()
        self._head.setCursor(Qt.PointingHandCursor)
        head = QHBoxLayout(self._head)
        head.setContentsMargins(dp(16), dp(9), dp(12), dp(9))
        head.setSpacing(dp(12))
        head.addWidget(_label(title, "panelTitle"))
        self._lead_pill = QLabel(lead)
        self._lead_pill.setVisible(bool(lead))
        head.addWidget(self._lead_pill, 0, Qt.AlignVCenter)
        order_box = QWidget()
        self._order = QHBoxLayout(order_box)
        self._order.setContentsMargins(0, 0, 0, 0)
        self._order.setSpacing(dp(6))
        head.addWidget(order_box)
        head.addStretch(1)
        self.columns = [
            _MonsterColumn(data, assets_dir, (skills_by_uid or {}).get(int(data[0].unit_id)) or [],
                           bool(leader_uid) and int(data[0].unit_id) == int(leader_uid), before, show_runes=show_runes)
            for data in units
        ]
        worn = [col.efficiency for col in self.columns if col.runes]
        if worn:
            head.addWidget(_label(tr("card.eff_average"), "dim"))
            head.addWidget(_label(f"{sum(worn) / len(worn):.1f}%", "bold"))
        self._fold = QPushButton()
        self._fold.setObjectName("fold")
        self._fold.clicked.connect(self._toggle)
        head.addWidget(self._fold)
        root.addWidget(self._head)

        body = QHBoxLayout()
        body.setSpacing(1)
        last = len(self.columns) - 1
        for i, col in enumerate(self.columns):
            tint = _mix(QColor(c["card_bg"]), col.accent, 0.20).name()
            col.setObjectName("monsterColumn")
            col.setStyleSheet(
                f"QFrame#monsterColumn {{ background: qlineargradient(x1:0, y1:0, x2:0.3, y2:1, stop:0 {tint},"
                f" stop:1 {c['card_bg']}); border: none;"
                f" border-bottom-left-radius: {dp(12) if i == 0 else 0}px;"
                f" border-bottom-right-radius: {dp(12) if i == last else 0}px; }}"
            )
            col.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # equal widths, whatever the texts need
            body.addWidget(col, 1)
        root.addLayout(body)
        self.set_battle(battle)
        self.set_expanded(expanded)

    def set_battle(self, battle: bool) -> None:
        for col in self.columns:
            col.set_battle(battle)
        self._lead_pill.setStyleSheet(pill_style("#ffc94d" if battle else _theme.C["text_disabled"]))
        self._lead_pill.setToolTip("" if battle else tr("card.lead_off"))
        while self._order.count():
            widget = self._order.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self._order.addWidget(_label(tr("card.turn_order"), "dim"))
        for i, col in enumerate(sorted(self.columns, key=lambda col: -col.battle_speed())):
            if i:
                self._order.addWidget(_label("›", "dim"))
            portrait = _Portrait()
            portrait.setFixedSize(dp(27), dp(27))
            portrait.set_unit(col.icon, col.accent)
            portrait.setToolTip(col.name)
            self._order.addWidget(portrait)
            self._order.addWidget(_label(str(col.value("SPD")), "bold"))

    def set_expanded(self, expanded: bool) -> None:
        self.expanded = bool(expanded)
        self.setCursor(Qt.ArrowCursor if self.expanded else Qt.PointingHandCursor)
        for col in self.columns:
            col.set_expanded(self.expanded)
        self._fold.setText("▴" if self.expanded else "▾")
        self._fold.setToolTip(tr("card.fold") if self.expanded else tr("card.unfold"))

    def _toggle(self) -> None:
        self.set_expanded(not self.expanded)
        self.toggled.emit()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        # the folded panel opens with a click anywhere, the open one closes from its header
        if event.button() == Qt.LeftButton and (not self.expanded or event.position().y() <= self._head.geometry().bottom()):
            self._toggle()
        super().mousePressEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        for col in self.columns:
            col.arrange(self.width() // max(1, len(self.columns)))
