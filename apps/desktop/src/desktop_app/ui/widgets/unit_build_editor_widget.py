from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from desktop_app.domain.artifact_effects import artifact_effect_is_legacy, artifact_effect_label
from desktop_app.domain.build_editor_helpers import (
    min_totals_for_build,
    parse_set_options_to_slot_ids,
    unit_base_stats_for_min,
)
from desktop_app.domain.models import compute_unit_stats
from desktop_app.domain.presets import ARTIFACT_MAIN_KEYS, Build, MAINSTAT_KEYS, SET_NAMES, SET_SIZES
from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp
from desktop_app.ui import theme as _theme
from desktop_app.ui.rune_optimization_widget import _main_label
from desktop_app.ui.siege_cards_widget import _artifact_stat_bonus, _artifact_type_icon, _rune_set_icon_cached
from desktop_app.ui.widgets import chips
from desktop_app.ui.widgets.close_button import _mix
from desktop_app.ui.widgets.def_board import pill_style
from desktop_app.ui.widgets.picker_field import PickerField
from desktop_app.ui.widgets.selection_combos import _NoScrollComboBox
from desktop_app.ui.widgets.unit_slot_card import _Portrait, element_colour

if TYPE_CHECKING:
    from desktop_app.domain.models import AccountData
    from desktop_app.engine.off_optimizer import StrategyRole


_TABLE_STATS = ("HP", "ATK", "DEF", "SPD", "CR", "CD", "RES", "ACC")
_PCT_STATS = ("CR", "CD", "RES", "ACC")
_ROLE_COLOURS = {
    "speed": "elem_water", "filled": "accent", "damage": "orange", "survival": "green",
    "opener": "elem_water", "support": "accent", "fast_enough_damage": "orange",
    "tank_fast": "elem_water", "tank_damage": "orange",
}
# Slot-specific mains first, then the %/flat mains every even slot can roll.
_SLOT_MAINS = {2: ["SPD"], 4: ["CR", "CD"], 6: ["RES", "ACC"]}
_ASSETS = str(Path(__file__).resolve().parents[2] / "assets")


def role_colour(role: "StrategyRole") -> str:
    return _theme.C[_ROLE_COLOURS[role.name]]


def mark_community_suggestion(widget: QWidget, on: bool) -> None:
    if bool(widget.property("communitySuggestion")) == on:
        return
    widget.setProperty("communitySuggestion", on)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def _artifact_kind_label(type_id: int) -> str:
    if type_id == 1:
        return tr("artifact.attribute")
    if type_id == 2:
        return tr("artifact.type")
    return str(type_id)


def _artifact_effect_label_str(effect_id: int) -> str:
    return artifact_effect_label(effect_id, fallback_prefix="Effekt")


def set_art_focus_combo_value(cmb: Any, value: str) -> None:
    sval = str(value or "").upper()
    if sval not in ("HP", "ATK", "DEF"):
        return
    idx = cmb.findData(sval)
    if idx >= 0:
        cmb.setCurrentIndex(idx)


def set_art_sub_combo_value(cmb: QComboBox, effect_id: int) -> None:
    eid = int(effect_id or 0)
    if eid <= 0:
        return
    idx = cmb.findData(eid)
    if idx < 0:
        cmb.addItem(_artifact_effect_label_str(eid), eid)
        idx = cmb.findData(eid)
    if idx >= 0:
        cmb.setCurrentIndex(idx)


# ----------------------------------------------------------------------
# Pickers
# ----------------------------------------------------------------------

# In-game order: 4-sets first, then 2-sets.
SET_GROUPS = (
    (5, 8, 3, 13, 10, 11),
    (4, 19, 15, 16, 14, 17, 18, 1, 24, 7, 2, 6, 21, 22, 23, 20),
)


class SetPicker(PickerField):
    """Rune sets of one set slot; once a set is picked only sets of the same size (2/4) stay selectable."""

    EXCLUDED_SET_IDS = {25}  # Intangible is handled automatically by the optimizer.

    def __init__(self, title: str, parent: QWidget | None = None):
        self._enforced_size: int | None = None
        super().__init__(title, SET_GROUPS, SET_NAMES.__getitem__,
                         icon=lambda sid: _rune_set_icon_cached(_ASSETS, sid), parent=parent)

    def checked_ids(self) -> List[int]:
        return sorted(self.checked)

    def checked_sizes(self) -> set[int]:
        return {int(SET_SIZES.get(s, 2)) for s in self.checked}

    def selected_size(self) -> int | None:
        sizes = self.checked_sizes()
        return next(iter(sizes)) if len(sizes) == 1 else None

    def set_enforced_size(self, size: int | None) -> None:
        self._enforced_size = int(size) if size in (2, 4) else None
        if self._enforced_size:
            self.checked = {s for s in self.checked if SET_SIZES.get(s, 2) == self._enforced_size}
        self._refresh()

    def clear_checked(self) -> None:
        self.set_checked_ids([])

    def set_checked_ids(self, set_ids: List[int]) -> None:
        ids = [int(x) for x in (set_ids or []) if int(x) in self._keys]
        size = self._enforced_size or (int(SET_SIZES.get(ids[0], 2)) if ids else None)
        self.set_checked(s for s in ids if SET_SIZES.get(s, 2) == size)

    def _selectable(self, key: int) -> bool:
        size = self._enforced_size or self.selected_size()
        return size is None or SET_SIZES.get(key, 2) == size


class MainstatPicker(PickerField):
    """Allowed mainstats of one rune slot."""

    def __init__(self, slot: int, parent: QWidget | None = None):
        flat = ("HP", "ATK", "DEF")
        super().__init__(
            tr("build.slot", n=slot),
            (_SLOT_MAINS[slot] + ["HP%", "ATK%", "DEF%"], flat),
            lambda key: _main_label(key) + ("+" if key in flat else ""),
            tooltip=lambda key: tr("build.flat_main") if key in flat else "",
            parent=parent,
        )

    def checked_values(self) -> List[str]:
        return [k for k in MAINSTAT_KEYS if k in self.checked]

    def set_checked_values(self, values: List[str]) -> None:
        self.set_checked(str(v) for v in (values or []))


class SegmentedChoice(QWidget):
    """Single choice as a row of chips with the QComboBox calls the build dialog uses."""

    currentIndexChanged = Signal(int)

    def __init__(self, items: List[tuple[str, Any]], parent: QWidget | None = None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(dp(4))
        self._data = [data for _label, data in items]
        self._group = QButtonGroup(self)
        for i, (label, _data) in enumerate(items):
            self._group.addButton(chips.chip(row, label), i)
        row.addStretch(1)
        self._group.button(0).setChecked(True)
        self._group.idToggled.connect(self._on_toggled)

    def _on_toggled(self, index: int, on: bool) -> None:
        mark_community_suggestion(self._group.button(index), False)
        if on:
            self.currentIndexChanged.emit(index)

    def mark_community_suggestion(self) -> None:
        if self.currentData():
            mark_community_suggestion(self._group.checkedButton(), True)

    def currentIndex(self) -> int:  # noqa: N802
        return self._group.checkedId()

    def currentData(self) -> Any:  # noqa: N802
        return self._data[self.currentIndex()]

    def findData(self, data: Any) -> int:  # noqa: N802
        return self._data.index(data) if data in self._data else -1

    def setCurrentIndex(self, index: int) -> None:  # noqa: N802
        self._group.button(int(index)).setChecked(True)


def _current_stats(account: "AccountData | None", unit_id: int, rune_mode: str) -> Dict[str, int]:
    unit = account.units_by_id.get(int(unit_id)) if account else None
    if unit is None:
        return {}
    runes = account.equipped_runes_for(int(unit_id), rune_mode)
    artifacts = _artifact_stat_bonus(list(account.equipped_artifacts_for(int(unit_id), rune_mode, fill_missing_from_pve=False).values()))
    stats = compute_unit_stats(unit, runes, relic_pct=account.relic_stat_pct(int(unit_id)))
    return {stat: value + artifacts[stat] for stat, value in stats.items()}


def _card(title: str, *actions: QWidget) -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("editorCard")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(dp(14), dp(10), dp(14), dp(14))
    lay.setSpacing(dp(10))
    head = QHBoxLayout()
    head.setSpacing(dp(6))
    lbl = QLabel(title)
    lbl.setObjectName("editorCardTitle")
    head.addWidget(lbl)
    head.addStretch(1)
    for action in actions:
        head.addWidget(action)
    lay.addLayout(head)
    return card, lay


def _action(text: str, tooltip: str, on_click, on_all=None, all_tooltip: str = "") -> QWidget:
    """Chip for this monster; with on_all a glued ▾ chip offers the same action for all monsters."""
    btn = QPushButton(text)
    btn.setProperty("chip", True)
    btn.setToolTip(tooltip)
    btn.clicked.connect(lambda _chk=False: on_click())
    if on_all is None:
        return btn
    btn.setProperty("split", "left")
    arrow = QPushButton("▾")
    arrow.setProperty("chip", True)
    arrow.setProperty("split", "right")
    arrow.setToolTip(all_tooltip)
    menu = QMenu(arrow)
    menu.setToolTipsVisible(True)
    for_all = menu.addAction(tr("build.for_all"))
    for_all.setToolTip(all_tooltip)
    for_all.triggered.connect(lambda _chk=False: on_all())
    arrow.clicked.connect(lambda _chk=False: menu.exec(arrow.mapToGlobal(QPoint(0, arrow.height()))))
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(0)
    row.addWidget(btn)
    row.addWidget(arrow)
    return box


def unit_colour(account: "AccountData | None", unit_id: int) -> QColor:
    unit = account.units_by_id.get(int(unit_id)) if account else None
    return element_colour({1: "Water", 2: "Fire", 3: "Wind", 4: "Light", 5: "Dark"}.get(unit.attribute if unit else 0, ""))


def _show_weight(slider: QSlider, word: QLabel) -> None:
    """Colour the slider and name its value (0 = ignored, 5 = normal, 10 = double weight)."""
    c, value = _theme.C, slider.value()
    level = 0 if value == 0 else 1 if value < 4 else 2 if value < 7 else 3 if value < 9 else 4
    colour = (c["text_disabled"], c["text_dim"], c["elem_water"], c["accent"], c["orange"])[level]
    word.setText(tr(f"build.weight_{level}"))
    word.setStyleSheet(f"color: {colour}; font-weight: 600;")
    slider.setToolTip(f"{tr('tooltip.stat_weights')}\n{value / 10:.1f}")
    slider.setStyleSheet(
        f"QSlider::groove:horizontal {{ height: {dp(6)}px; background: {c['bg_input']}; border-radius: {dp(3)}px; }}"
        f"QSlider::sub-page:horizontal {{ background: {colour}; border-radius: {dp(3)}px; }}"
        f"QSlider::handle:horizontal {{ width: {dp(14)}px; height: {dp(14)}px; margin: -{dp(6)}px 0;"
        f" background: {c['text']}; border: {dp(2)}px solid {colour}; border-radius: {dp(9)}px; }}"
    )


def _sub_head(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("editorSubHead")
    return lbl


@dataclass
class UnitEditorRefs:
    set1: Any
    set2: Any
    set3: Any
    ms2: Any
    ms4: Any
    ms6: Any
    art_attr_focus: Any
    art_type_focus: Any
    art_attr_sub1: Any
    art_attr_sub2: Any
    art_type_sub1: Any
    art_type_sub2: Any
    min_spd: Any
    min_hp: Any
    min_atk: Any
    min_def: Any
    min_cr: Any
    min_cd: Any
    min_res: Any
    min_acc: Any
    wt_hp: Any
    wt_atk: Any
    wt_def: Any
    wt_spd: Any
    wt_cr: Any
    wt_cd: Any
    wt_res: Any
    wt_acc: Any
    community_status_label: Any

    def all_min_spins(self) -> Dict[str, Any]:
        return {
            "SPD": self.min_spd,
            "HP": self.min_hp,
            "ATK": self.min_atk,
            "DEF": self.min_def,
            "CR": self.min_cr,
            "CD": self.min_cd,
            "RES": self.min_res,
            "ACC": self.min_acc,
        }

    def all_stat_weight_sliders(self) -> Dict[str, Any]:
        return {
            "HP": self.wt_hp,
            "ATK": self.wt_atk,
            "DEF": self.wt_def,
            "SPD": self.wt_spd,
            "CR": self.wt_cr,
            "CD": self.wt_cd,
            "RES": self.wt_res,
            "ACC": self.wt_acc,
        }


class _MinSpin(QSpinBox):
    """A click selects the content, so typing replaces it. Qt rejects digits typed into the "no min" text."""

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        QTimer.singleShot(0, self.selectAll)  # after the click has placed its cursor

    def keyPressEvent(self, event) -> None:
        if self.value() == self.minimum() and self.text() == self.specialValueText():
            self.selectAll()  # a second click has removed the selection
        super().keyPressEvent(event)


class UnitBuildEditorWidget(QScrollArea):
    """Self-contained per-unit build editor page.

    Emits action signals instead of calling dialog methods directly, so the
    dialog can connect and handle them without tight coupling.
    """

    load_current_runes_requested = Signal(object)
    load_pref_runes_requested = Signal(object)
    load_community_trends_requested = Signal(object)
    save_pref_runes_requested = Signal(object)
    load_pref_artifacts_requested = Signal(object)
    save_pref_artifacts_requested = Signal(object)
    # Same actions for every monster in the dialog (the ▾ next to a chip).
    load_current_runes_all_requested = Signal()
    load_pref_runes_all_requested = Signal()
    load_community_trends_all_requested = Signal()
    load_pref_artifacts_all_requested = Signal()
    # Emitted when any set selection changes; the dialog syncs constraints.
    set_constraints_changed = Signal(object)

    def __init__(
        self,
        unit_id: int,
        build: Build,
        account: "AccountData | None",
        artifact_options_by_type: Dict[int, List[int]],
        has_rune_pref: bool,
        has_artifact_pref: bool,
        community_status_text: str,
        parent: QWidget | None = None,
        rune_mode: str = "pve",
        can_load_current: bool = False,
        name: str = "",
        icon: QIcon | None = None,
        role_combo: QComboBox | None = None,
        tick_combo: QComboBox | None = None,
        skill_combo: QComboBox | None = None,
        weight_start: Dict[str, float] | None = None,
    ) -> None:
        super().__init__(parent)
        self._weight_start = dict(weight_start or {})  # slider positions where the build has no weight of its own
        self._own_weights = set(getattr(build, "stat_weights", {}) or {})
        self._skill_combo = skill_combo
        self._name, self._icon, self._role_combo, self._tick_combo = name, icon or QIcon(), role_combo, tick_combo
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self._unit_id = int(unit_id)
        self._refs: UnitEditorRefs | None = None
        self._setup_ui(
            build, account, artifact_options_by_type,
            has_rune_pref, has_artifact_pref, community_status_text, rune_mode, can_load_current,
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def refs(self) -> UnitEditorRefs:
        assert self._refs is not None, "UnitBuildEditorWidget not yet initialized"
        return self._refs

    def set_position(self, text: str) -> None:
        self._position.setText(text)

    def set_role(self, role: "StrategyRole") -> None:
        """Name what the strategy builds the monster for and hide the settings that do not count for it."""
        self._role.setText(tr(f"build.role_{role.name}"))
        self._role.setToolTip(tr("build.role_tip_damage_only" if role.name == "damage" and not role.uses_weights else f"build.role_tip_{role.name}"))
        self._role.setStyleSheet(pill_style(role_colour(role)))
        self._role.show()
        if self._tick_combo is not None:
            self._tick_box.setVisible(role.uses_tick)
        if self._skill_combo is not None:
            self._skill_box.setVisible("damage" in role.name)
        for widget in self._weight_widgets:
            widget.setVisible(role.uses_weights)
        # The sliders the user left alone follow the role, or its old start would be saved as the user's own choice.
        for stat, slider in self.refs.all_stat_weight_sliders().items():
            if stat not in self._own_weights and slider.value() == round(self._weight_start.get(stat, 0.5) * 10):
                slider.setValue(round(role.stat_weights.get(stat, 0.5) * 10))
        self._weight_start = dict(role.stat_weights)
        self._stats_hint.setText(tr("build.stat_targets_short" if role.uses_weights else "build.stat_targets_damage"))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._arrange_cards()

    def _arrange_cards(self) -> None:
        """Runes, stats and artifacts side by side; in a narrow dialog the artifacts move below the runes."""
        room = self.viewport().width()
        self._header_grid.removeWidget(self._actions)
        self._header_grid.addWidget(self._actions, *((0, 1) if room >= dp(1290) else (1, 0)))
        wide = room >= dp(1120)
        if wide == self._wide:
            return
        self._wide = wide
        runes, stats, artifacts = self._cards
        for card in self._cards:
            self._card_grid.removeWidget(card)
        self._card_grid.addWidget(runes, 0, 0)
        self._card_grid.addWidget(stats, 0, 1, 1 if wide else 2, 1)
        self._card_grid.addWidget(artifacts, *((0, 2) if wide else (1, 0)))
        for col, stretch in enumerate((10, 16, 10) if wide else (10, 13, 0)):
            self._card_grid.setColumnStretch(col, stretch)

    def set_community_status(self, text: str) -> None:
        if self._refs is not None:
            self._refs.community_status_label.setText(str(text or ""))

    # ------------------------------------------------------------------
    # Widget factory helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _make_art_focus() -> SegmentedChoice:
        return SegmentedChoice([(tr("ui.any"), "")] + [(_main_label(k), str(k)) for k in ARTIFACT_MAIN_KEYS])

    @staticmethod
    def _make_art_sub_combo(artifact_type: int, options_by_type: Dict[int, List[int]], n: int) -> QComboBox:
        cmb = _NoScrollComboBox()
        cmb.addItem(f"{tr(f'build.sub{n}')} · {tr('ui.any').lower()}", 0)
        eids = list(options_by_type.get(int(artifact_type), []))
        eids.sort(key=lambda x: (artifact_effect_is_legacy(int(x)), int(x)))
        for eid in eids:
            cmb.addItem(_artifact_effect_label_str(int(eid)), int(eid))
        cmb.setToolTip(tr("tooltip.art_sub", kind=_artifact_kind_label(int(artifact_type))))
        cmb.setMinimumWidth(dp(150))
        cmb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)  # effect names are long, the list shows them in full
        cmb.view().setMinimumWidth(dp(340))
        cmb.currentIndexChanged.connect(lambda _: mark_community_suggestion(cmb, False))
        return cmb

    @staticmethod
    def _make_min_stat_spin(key: str, value: int) -> QSpinBox:
        spin = _MinSpin()
        spin.setRange(0, 99999)
        spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
        spin.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        spin.setSpecialValueText(tr("build.no_min"))
        if key in _PCT_STATS:
            spin.setSuffix("%")
        spin.setValue(int(value))
        spin.setFixedWidth(dp(96))
        return spin

    @staticmethod
    def _make_stat_weight_slider(value: float) -> QSlider:
        slider = QSlider(Qt.Horizontal)
        slider.setRange(0, 10)
        slider.setSingleStep(1)
        slider.setPageStep(1)
        slider.setValue(int(round(float(value) * 10)))
        slider.setMinimumWidth(dp(90))
        slider.setCursor(Qt.PointingHandCursor)
        return slider

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _setup_ui(
        self,
        build: Build,
        account: "AccountData | None",
        artifact_options_by_type: Dict[int, List[int]],
        has_rune_pref: bool,
        has_artifact_pref: bool,
        community_status_text: str,
        rune_mode: str,
        can_load_current: bool,
    ) -> None:
        uid = self._unit_id
        content = QWidget()
        content.setObjectName("unitBuildEditorRoot")
        self.setWidget(content)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(dp(18), dp(14), dp(18), dp(14))
        content_layout.setSpacing(dp(12))

        # ---- Rune sets ----
        set_pickers = [SetPicker(tr(f"header.set{n}")) for n in (1, 2, 3)]
        for picker, tip in zip(set_pickers, ("tooltip.set_multi", "tooltip.set_multi", "tooltip.set3")):
            picker.setToolTip(tr(tip))
            picker.selection_changed.connect(lambda: self.set_constraints_changed.emit(uid))
        for picker, ids in zip(set_pickers, parse_set_options_to_slot_ids(build.set_options or [])):
            picker.set_checked_ids(ids)

        # ---- Mainstats ----
        mains = {slot: MainstatPicker(slot) for slot in (2, 4, 6)}
        for slot, widget in mains.items():
            if (build.mainstats or {}).get(slot):
                widget.set_checked_values([str(x) for x in build.mainstats[slot]])

        # ---- Artifacts ----
        art_attr_focus = self._make_art_focus()
        art_type_focus = self._make_art_focus()
        art_attr_focus.setToolTip(tr("tooltip.art_attr_focus"))
        art_type_focus.setToolTip(tr("tooltip.art_type_focus"))
        artifact_focus = dict(getattr(build, "artifact_focus", {}) or {})
        attr_focus_values = [str(x).upper() for x in (artifact_focus.get("attribute") or []) if str(x)]
        type_focus_values = [str(x).upper() for x in (artifact_focus.get("type") or []) if str(x)]
        if attr_focus_values:
            set_art_focus_combo_value(art_attr_focus, attr_focus_values[0])
        if type_focus_values:
            set_art_focus_combo_value(art_type_focus, type_focus_values[0])

        art_attr_sub1 = self._make_art_sub_combo(1, artifact_options_by_type, 1)
        art_attr_sub2 = self._make_art_sub_combo(1, artifact_options_by_type, 2)
        art_type_sub1 = self._make_art_sub_combo(2, artifact_options_by_type, 1)
        art_type_sub2 = self._make_art_sub_combo(2, artifact_options_by_type, 2)
        artifact_substats = dict(getattr(build, "artifact_substats", {}) or {})
        attr_subs = [int(x) for x in (artifact_substats.get("attribute") or []) if int(x) > 0][:2]
        type_subs = [int(x) for x in (artifact_substats.get("type") or []) if int(x) > 0][:2]
        for cmb, eid in zip((art_attr_sub1, art_attr_sub2), attr_subs):
            set_art_sub_combo_value(cmb, eid)
        for cmb, eid in zip((art_type_sub1, art_type_sub2), type_subs):
            set_art_sub_combo_value(cmb, eid)

        # ---- Stat targets: min values + optimizer weights ----
        base_stats = unit_base_stats_for_min(account, uid)
        current = _current_stats(account, uid, rune_mode)
        min_totals = min_totals_for_build(dict(getattr(build, "min_stats", {}) or {}), base_stats)
        min_spins: Dict[str, QSpinBox] = {key: self._make_min_stat_spin(key, min_totals[key]) for key in _TABLE_STATS}
        # 0.0 = ignore, 0.5 = neutral (default), 1.0 = double weight in optimizer
        current_weights = {**self._weight_start, **(getattr(build, "stat_weights", {}) or {})}
        weights: Dict[str, QSlider] = {
            key: self._make_stat_weight_slider(float(current_weights.get(key, 0.5))) for key in _TABLE_STATS
        }

        def _pct(key: str, value: int) -> str:
            return f"{value:,}{'%' if key in _PCT_STATS else ''}".replace(",", ".")

        current_btns: Dict[str, QPushButton] = {}

        def _mark_short(key: str) -> None:
            # Red current value = the runes worn right now don't reach the minimum.
            short = bool(current) and min_spins[key].value() > int(current.get(key, 0))
            current_btns[key].setStyleSheet(f"color: {_theme.C['red']};" if short else "")
            min_spins[key].setStyleSheet("" if min_spins[key].value() else f"color: {_theme.C['text_dim']};")

        self._weight_widgets: List[QWidget] = []
        stats_grid = QGridLayout()
        stats_grid.setHorizontalSpacing(dp(12))
        stats_grid.setVerticalSpacing(dp(5))
        for row, key in enumerate(_TABLE_STATS):
            if row:
                line = QFrame()
                line.setObjectName("editorLine")
                line.setFixedHeight(1)
                stats_grid.addWidget(line, 2 * row - 1, 0, 1, 5)
            name = QLabel(_main_label(key))
            name.setObjectName("editorStatName")
            stats_grid.addWidget(name, 2 * row, 0)
            values = QVBoxLayout()
            values.setSpacing(0)
            cur_btn = QPushButton(_pct(key, int(current[key])) if current else "–")
            cur_btn.setObjectName("editorCurrent")
            cur_btn.setEnabled(bool(current))
            cur_btn.setToolTip(tr("build.use_current"))
            cur_btn.setCursor(Qt.PointingHandCursor)
            cur_btn.clicked.connect(lambda _chk=False, k=key: min_spins[k].setValue(int(current[k])))
            current_btns[key] = cur_btn
            values.addWidget(cur_btn, 0, Qt.AlignRight)
            base = QLabel(f"{tr('build.col_base')} {_pct(key, int(base_stats.get(key, 0) or 0))}")
            base.setObjectName("editorSmall")
            values.addWidget(base, 0, Qt.AlignRight)
            stats_grid.addLayout(values, 2 * row, 1)
            min_spins[key].valueChanged.connect(lambda _v, k=key: _mark_short(k))
            _mark_short(key)
            stats_grid.addWidget(min_spins[key], 2 * row, 2)
            word = QLabel()
            word.setFixedWidth(dp(70))
            stats_grid.addWidget(weights[key], 2 * row, 3)
            stats_grid.addWidget(word, 2 * row, 4)
            self._weight_widgets += [weights[key], word]
            weights[key].valueChanged.connect(lambda _v, s=weights[key], w=word: _show_weight(s, w))
            _show_weight(weights[key], word)
        stats_grid.setColumnStretch(3, 1)

        # ---- Layout: header with the actions for runes and artifacts together ----
        def _load_template() -> None:
            self.load_pref_runes_requested.emit(uid)
            self.load_pref_artifacts_requested.emit(uid)

        def _load_template_all() -> None:
            self.load_pref_runes_all_requested.emit()
            self.load_pref_artifacts_all_requested.emit()

        def _save_template() -> None:
            self.save_pref_artifacts_requested.emit(uid)
            self.save_pref_runes_requested.emit(uid)

        actions = []
        if can_load_current:
            actions.append(_action(
                tr("build.current"), tr("tooltip.load_current_runes_unit"),
                lambda: self.load_current_runes_requested.emit(uid),
                self.load_current_runes_all_requested.emit, tr("tooltip.load_current_runes"),
            ))
        actions += [
            _action(
                tr("build.load"),
                tr("tooltip.load_template") if has_rune_pref or has_artifact_pref else tr("tooltip.load_template_missing"),
                _load_template, _load_template_all, tr("tooltip.load_template_all"),
            ),
            _action(tr("build.community"), tr("tooltip.load_community_trends"),
                    lambda: self.load_community_trends_requested.emit(uid),
                    self.load_community_trends_all_requested.emit, tr("tooltip.load_community_trends_all")),
            _action(tr("build.save"), tr("tooltip.save_template"), _save_template),
        ]
        c = _theme.C
        accent = unit_colour(account, uid)
        header = QFrame()
        header.setObjectName("editorHeader")
        self._header_grid = QGridLayout(header)
        self._header_grid.setContentsMargins(dp(16), dp(12), dp(16), dp(12))
        self._header_grid.setSpacing(dp(12))
        self._header_grid.setColumnStretch(0, 1)
        head = QHBoxLayout()
        head.setSpacing(dp(16))
        self._header_grid.addLayout(head, 0, 0)
        portrait = _Portrait()
        portrait.setFixedSize(dp(84), dp(84))
        portrait.setCursor(Qt.ArrowCursor)
        portrait.set_unit(self._icon, accent)
        head.addWidget(portrait)
        title_col = QVBoxLayout()
        title_col.setSpacing(dp(2))
        title_col.addStretch(1)
        title = QLabel(self._name)
        title.setObjectName("editorName")
        title_col.addWidget(title)
        place_row = QHBoxLayout()
        place_row.setSpacing(dp(8))
        title_col.addLayout(place_row)
        self._position = QLabel()
        self._position.setObjectName("editorDim")
        place_row.addWidget(self._position)
        self._role = QLabel()
        self._role.hide()  # only the off optimizer has strategies
        place_row.addWidget(self._role)
        place_row.addStretch(1)
        title_col.addStretch(1)
        head.addLayout(title_col)
        for label, combo in (("build.role", self._role_combo), ("build.skill", self._skill_combo), ("build.tick", self._tick_combo)):
            if combo is None:
                continue
            box = QWidget()
            col = QVBoxLayout(box)
            col.setContentsMargins(dp(12), 0, 0, 0)
            col.setSpacing(dp(3))
            col.addStretch(1)
            col.addWidget(_sub_head(tr(label)))
            col.addWidget(combo)
            col.addStretch(1)
            head.addWidget(box)
            combo.show()
            if combo is self._tick_combo:
                self._tick_box = box
            elif combo is self._skill_combo:
                self._skill_box = box
        head.addStretch(1)
        self._actions = QWidget()
        action_row = QHBoxLayout(self._actions)
        action_row.setContentsMargins(0, 0, 0, 0)
        action_row.setSpacing(dp(12))
        for action in actions:
            action_row.addWidget(action)
        action_row.addStretch(1)
        content_layout.addWidget(header)

        # ---- Layout: runes card ----
        runes_card, runes_lay = _card(tr("group.build_runes"))
        runes_lay.setSpacing(dp(7))
        runes_lay.addWidget(_sub_head(tr("group.build_rune_sets")))
        for picker in set_pickers:
            runes_lay.addWidget(picker)
        runes_lay.addSpacing(dp(6))
        runes_lay.addWidget(_sub_head(tr("group.build_mainstats")))
        for slot in (2, 4, 6):
            runes_lay.addWidget(mains[slot])
        community_status_lbl = QLabel(community_status_text)
        community_status_lbl.setObjectName("editorSmall")
        community_status_lbl.setWordWrap(True)
        runes_lay.addWidget(community_status_lbl)
        runes_lay.addStretch(1)

        # ---- Layout: stat targets card ----
        self._stats_hint = QLabel(tr("build.stat_targets_short"))
        self._stats_hint.setObjectName("editorSmall")
        stats_card, stats_lay = _card(tr("group.build_stat_targets"), self._stats_hint)
        stats_card.setToolTip(tr("build.stat_targets_hint"))
        stats_lay.addLayout(stats_grid)
        stats_lay.addStretch(1)

        # ---- Layout: artifacts card ----
        art_card, art_lay = _card(tr("group.build_artifacts"))
        art_lay.setSpacing(dp(7))
        for kind, title_text, focus, subs in (
            (1, tr("artifact.attribute"), art_attr_focus, (art_attr_sub1, art_attr_sub2)),
            (2, tr("artifact.type"), art_type_focus, (art_type_sub1, art_type_sub2)),
        ):
            kind_row = QHBoxLayout()
            kind_row.setSpacing(dp(9))
            icon_lbl = QLabel()
            icon_lbl.setPixmap(_artifact_type_icon(kind).pixmap(dp(34), dp(34)))
            kind_row.addWidget(icon_lbl)
            kind_name = QLabel(title_text)
            kind_name.setObjectName("editorStatName")
            kind_row.addWidget(kind_name, 1)
            if kind == 2:
                art_lay.addSpacing(dp(10))
            art_lay.addLayout(kind_row)
            art_lay.addWidget(focus)
            for sub in subs:
                art_lay.addWidget(sub)
        art_lay.addStretch(1)

        self._cards = (runes_card, stats_card, art_card)
        self._card_grid = QGridLayout()
        self._card_grid.setSpacing(dp(12))
        self._wide: bool | None = None
        content_layout.addLayout(self._card_grid)
        content_layout.addStretch(1)
        self._arrange_cards()

        content.setStyleSheet(
            f"""
            QFrame#editorCard {{
                background: {c['bg_card']};
                border: 1px solid {c['border']};
                border-radius: {dp(10)}px;
            }}
            QFrame#editorHeader {{
                background: qlineargradient(x1:0, y1:0, x2:0.6, y2:0,
                    stop:0 {_mix(QColor(c['bg_card']), accent, 0.30).name()}, stop:1 {c['bg_card']});
                border: 1px solid {c['border']};
                border-radius: {dp(12)}px;
            }}
            QLabel#editorName {{ color: {c['text']}; font-weight: 700; font-size: 19pt; }}
            QLabel#editorCardTitle {{ color: {c['text']}; font-weight: 700; font-size: 13pt; }}
            QLabel#editorSubHead {{ color: {c['text_dim']}; font-weight: 600; }}
            QLabel#editorDim {{ color: {c['text_dim']}; }}
            QLabel#editorSmall {{ color: {c['text_dim']}; font-size: 9.5pt; }}
            QFrame#editorLine {{ background: {c['border']}; border: none; }}
            QFrame#editorHeader QPushButton[chip="true"] {{ color: {c['text']}; background: {c['bg_input']}; padding: {dp(4)}px {dp(11)}px; }}
            QFrame#editorHeader QPushButton[chip="true"][split="left"] {{
                border-top-right-radius: 0; border-bottom-right-radius: 0; padding-right: {dp(7)}px;
            }}
            QFrame#editorHeader QPushButton[chip="true"][split="right"] {{
                border-top-left-radius: 0; border-bottom-left-radius: 0; border-left: none;
                padding: {dp(4)}px {dp(7)}px {dp(4)}px {dp(5)}px;
            }}
            QLabel#editorStatName {{ color: {c['stat_key_color']}; font-weight: 700; }}
            QPushButton[chip="true"][communitySuggestion="true"]:checked,
            QComboBox[communitySuggestion="true"] {{
                color: {c['purple']}; border: 1px solid {c['purple']};
            }}
            QPushButton#editorCurrent {{
                background: transparent; border: none;
                padding: 0; min-height: 0; color: {c['text']}; font-size: 13pt; font-weight: 700;
            }}
            QPushButton#editorCurrent:hover {{ color: {c['accent']}; text-decoration: underline; }}
            QPushButton#editorCurrent:disabled {{ color: {c['text_disabled']}; }}
            """
        )

        self._refs = UnitEditorRefs(
            set1=set_pickers[0], set2=set_pickers[1], set3=set_pickers[2],
            ms2=mains[2], ms4=mains[4], ms6=mains[6],
            art_attr_focus=art_attr_focus, art_type_focus=art_type_focus,
            art_attr_sub1=art_attr_sub1, art_attr_sub2=art_attr_sub2,
            art_type_sub1=art_type_sub1, art_type_sub2=art_type_sub2,
            min_spd=min_spins["SPD"], min_hp=min_spins["HP"], min_atk=min_spins["ATK"],
            min_def=min_spins["DEF"], min_cr=min_spins["CR"], min_cd=min_spins["CD"],
            min_res=min_spins["RES"], min_acc=min_spins["ACC"],
            wt_hp=weights["HP"], wt_atk=weights["ATK"], wt_def=weights["DEF"], wt_spd=weights["SPD"],
            wt_cr=weights["CR"], wt_cd=weights["CD"], wt_res=weights["RES"], wt_acc=weights["ACC"],
            community_status_label=community_status_lbl,
        )
