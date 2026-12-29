from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, TYPE_CHECKING

from PySide6.QtCore import QPoint, Qt, Signal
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
from desktop_app.ui.siege_cards_widget import _rune_set_icon_cached
from desktop_app.ui.widgets import chips
from desktop_app.ui.widgets.picker_field import PickerField
from desktop_app.ui.widgets.selection_combos import _NoScrollComboBox

if TYPE_CHECKING:
    from desktop_app.domain.models import AccountData


_TABLE_STATS = ("HP", "ATK", "DEF", "SPD", "CR", "CD", "RES", "ACC")
_PCT_STATS = ("CR", "CD", "RES", "ACC")
# Slot-specific mains first, then the %/flat mains every even slot can roll.
_SLOT_MAINS = {2: ["SPD"], 4: ["CR", "CD"], 6: ["RES", "ACC"]}
_ASSETS = str(Path(__file__).resolve().parents[2] / "assets")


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
_SET_GROUPS = (
    (5, 8, 3, 13, 10, 11),
    (4, 19, 15, 16, 14, 17, 18, 1, 24, 7, 2, 6, 21, 22, 23, 20),
)


class SetPicker(PickerField):
    """Rune sets of one set slot; once a set is picked only sets of the same size (2/4) stay selectable."""

    EXCLUDED_SET_IDS = {25}  # Intangible is handled automatically by the optimizer.

    def __init__(self, title: str, parent: QWidget | None = None):
        self._enforced_size: int | None = None
        super().__init__(title, _SET_GROUPS, SET_NAMES.__getitem__,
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
    return compute_unit_stats(unit, runes, relic_pct=account.relic_stat_pct(int(unit_id)))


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
    ) -> None:
        super().__init__(parent)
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
    def _make_art_sub_combo(artifact_type: int, options_by_type: Dict[int, List[int]]) -> QComboBox:
        cmb = _NoScrollComboBox()
        cmb.addItem(tr("ui.any"), 0)
        eids = list(options_by_type.get(int(artifact_type), []))
        eids.sort(key=lambda x: (artifact_effect_is_legacy(int(x)), int(x)))
        for eid in eids:
            cmb.addItem(_artifact_effect_label_str(int(eid)), int(eid))
        cmb.setToolTip(tr("tooltip.art_sub", kind=_artifact_kind_label(int(artifact_type))))
        cmb.setMinimumWidth(dp(190))
        cmb.currentIndexChanged.connect(lambda _: mark_community_suggestion(cmb, False))
        return cmb

    @staticmethod
    def _make_min_stat_spin(key: str, value: int) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(0, 99999)
        spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
        spin.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        spin.setSpecialValueText("–")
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
        slider.setMinimumWidth(dp(80))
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
        content_layout.setContentsMargins(dp(4), dp(4), dp(4), dp(4))
        content_layout.setSpacing(dp(10))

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

        art_attr_sub1 = self._make_art_sub_combo(1, artifact_options_by_type)
        art_attr_sub2 = self._make_art_sub_combo(1, artifact_options_by_type)
        art_type_sub1 = self._make_art_sub_combo(2, artifact_options_by_type)
        art_type_sub2 = self._make_art_sub_combo(2, artifact_options_by_type)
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
        current_weights = dict(getattr(build, "stat_weights", {}) or {})
        weights: Dict[str, QSlider] = {
            key: self._make_stat_weight_slider(float(current_weights.get(key, 0.5))) for key in _TABLE_STATS
        }

        def _pct(key: str, value: int) -> str:
            return f"{value}{'%' if key in _PCT_STATS else ''}"

        current_btns: Dict[str, QPushButton] = {}

        def _mark_short(key: str) -> None:
            # Red current value = the runes worn right now don't reach the minimum.
            short = bool(current) and min_spins[key].value() > int(current.get(key, 0))
            current_btns[key].setStyleSheet(f"color: {_theme.C['red']};" if short else "")

        stats_grid = QGridLayout()
        stats_grid.setHorizontalSpacing(dp(14))
        stats_grid.setVerticalSpacing(dp(4))
        heads = ("", tr("build.col_base"), tr("build.col_current"), tr("build.col_min"), tr("build.col_weight"))
        for col, text in enumerate(heads):
            head = QLabel(text)
            head.setObjectName("editorColHead")
            if col == 4:
                head.setToolTip(tr("tooltip.stat_weights"))
            stats_grid.addWidget(head, 0, col, Qt.AlignLeft if col in (0, 4) else Qt.AlignRight)
        for row, key in enumerate(_TABLE_STATS, start=1):
            name = QLabel(_main_label(key))
            name.setObjectName("editorStatName")
            stats_grid.addWidget(name, row, 0)
            base = QLabel(_pct(key, int(base_stats.get(key, 0) or 0)))
            base.setObjectName("editorDim")
            stats_grid.addWidget(base, row, 1, Qt.AlignRight)
            cur_btn = QPushButton(_pct(key, int(current[key])) if current else "–")
            cur_btn.setObjectName("editorCurrent")
            cur_btn.setEnabled(bool(current))
            cur_btn.setToolTip(tr("build.use_current"))
            cur_btn.clicked.connect(lambda _chk=False, k=key: min_spins[k].setValue(int(current[k])))
            current_btns[key] = cur_btn
            stats_grid.addWidget(cur_btn, row, 2, Qt.AlignRight)
            min_spins[key].valueChanged.connect(lambda _v, k=key: _mark_short(k))
            _mark_short(key)
            stats_grid.addWidget(min_spins[key], row, 3, Qt.AlignRight)
            weight_cell = QHBoxLayout()
            weight_cell.setSpacing(dp(6))
            weight_cell.addWidget(weights[key], 1)
            val_lbl = QLabel(f"{weights[key].value() / 10:.1f}")
            val_lbl.setObjectName("editorDim")
            val_lbl.setFixedWidth(dp(24))
            val_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            weights[key].valueChanged.connect(lambda v, vl=val_lbl: vl.setText(f"{v / 10:.1f}"))
            weight_cell.addWidget(val_lbl)
            stats_grid.addLayout(weight_cell, row, 4)
        stats_grid.setColumnStretch(4, 1)

        # ---- Layout: runes card ----
        rune_actions = []
        if can_load_current:
            rune_actions.append(_action(
                tr("build.current"), tr("tooltip.load_current_runes_unit"),
                lambda: self.load_current_runes_requested.emit(uid),
                self.load_current_runes_all_requested.emit, tr("tooltip.load_current_runes"),
            ))
        rune_actions += [
            _action(
                tr("build.load"),
                tr("tooltip.load_preferred_runes") if has_rune_pref else tr("tooltip.load_preferred_runes_missing"),
                lambda: self.load_pref_runes_requested.emit(uid),
                self.load_pref_runes_all_requested.emit, tr("tooltip.load_preferred_runes_all"),
            ),
            _action(tr("build.community"), tr("tooltip.load_community_trends"),
                    lambda: self.load_community_trends_requested.emit(uid),
                    self.load_community_trends_all_requested.emit, tr("tooltip.load_community_trends_all")),
            _action(tr("build.save"), tr("tooltip.save_preferred_runes"),
                    lambda: self.save_pref_runes_requested.emit(uid)),
        ]
        runes_card, runes_lay = _card(tr("group.build_runes"), *rune_actions)
        runes_grid = QGridLayout()
        runes_grid.setHorizontalSpacing(dp(22))
        runes_grid.setVerticalSpacing(dp(8))
        runes_grid.addWidget(_sub_head(tr("group.build_rune_sets")), 0, 0)
        runes_grid.addWidget(_sub_head(tr("group.build_mainstats")), 0, 1)
        for row, (picker, slot) in enumerate(zip(set_pickers, (2, 4, 6)), start=1):
            runes_grid.addWidget(picker, row, 0, Qt.AlignTop)
            runes_grid.addWidget(mains[slot], row, 1, Qt.AlignTop)
        runes_grid.setColumnStretch(0, 1)
        runes_grid.setColumnStretch(1, 1)
        runes_lay.addLayout(runes_grid)
        community_status_lbl = QLabel(community_status_text)
        community_status_lbl.setObjectName("editorDim")
        community_status_lbl.setWordWrap(True)
        runes_lay.addWidget(community_status_lbl)

        # ---- Layout: stat targets card ----
        stats_card, stats_lay = _card(tr("group.build_stat_targets"))
        stats_card.setToolTip(tr("build.stat_targets_hint"))
        stats_lay.addLayout(stats_grid)
        stats_lay.addStretch(1)

        # ---- Layout: artifacts card ----
        art_card, art_lay = _card(
            tr("group.build_artifacts"),
            _action(
                tr("build.load"),
                tr("tooltip.load_preferred_artifacts") if has_artifact_pref
                else tr("tooltip.load_preferred_artifacts_missing"),
                lambda: self.load_pref_artifacts_requested.emit(uid),
                self.load_pref_artifacts_all_requested.emit, tr("tooltip.load_preferred_artifacts_all"),
            ),
            _action(tr("build.save"), tr("tooltip.save_preferred_artifacts"),
                    lambda: self.save_pref_artifacts_requested.emit(uid)),
        )
        art_grid = QGridLayout()
        art_grid.setHorizontalSpacing(dp(10))
        art_grid.setVerticalSpacing(dp(6))
        art_rows = (
            (tr("artifact.attribute"), art_attr_focus, art_attr_sub1, art_attr_sub2),
            (tr("artifact.type"), art_type_focus, art_type_sub1, art_type_sub2),
        )
        row = 0
        for title, focus, sub1, sub2 in art_rows:
            if row:
                art_grid.setRowMinimumHeight(row, dp(6))
                row += 1
            art_grid.addWidget(_sub_head(title), row, 0, 1, 2)
            for label, widget in (("build.main", focus), ("build.sub1", sub1), ("build.sub2", sub2)):
                row += 1
                art_grid.addWidget(QLabel(tr(label)), row, 0)
                art_grid.addWidget(widget, row, 1)
            row += 1
        art_grid.setColumnStretch(1, 1)
        art_lay.addLayout(art_grid)
        art_lay.addStretch(1)

        bottom = QHBoxLayout()
        bottom.setSpacing(dp(10))
        bottom.addWidget(stats_card, 3)
        bottom.addWidget(art_card, 2)
        content_layout.addWidget(runes_card)
        content_layout.addLayout(bottom)
        content_layout.addStretch(1)

        c = _theme.C
        content.setStyleSheet(
            f"""
            QFrame#editorCard {{
                background: {c['bg_card']};
                border: 1px solid {c['border']};
                border-radius: {dp(10)}px;
            }}
            QLabel#editorCardTitle {{ color: {c['text']}; font-weight: 700; font-size: {dp(14)}px; }}
            QLabel#editorSubHead, QLabel#editorColHead {{ color: {c['text_dim']}; font-weight: 600; }}
            QLabel#editorDim {{ color: {c['text_dim']}; }}
            QFrame#editorCard QPushButton[chip="true"] {{ padding: {dp(3)}px {dp(9)}px; }}
            QFrame#editorCard QPushButton[chip="true"][split="left"] {{
                border-top-right-radius: 0; border-bottom-right-radius: 0; padding-right: {dp(7)}px;
            }}
            QFrame#editorCard QPushButton[chip="true"][split="right"] {{
                border-top-left-radius: 0; border-bottom-left-radius: 0; border-left: none;
                padding: {dp(3)}px {dp(7)}px {dp(3)}px {dp(5)}px;
            }}
            QLabel#editorStatName {{ color: {c['text']}; font-weight: 600; }}
            QPushButton[chip="true"][communitySuggestion="true"]:checked,
            QComboBox[communitySuggestion="true"] {{
                color: {c['purple']}; border: 1px solid {c['purple']};
            }}
            QPushButton#editorCurrent {{
                background: transparent; border: none;
                padding: {dp(2)}px {dp(4)}px; color: {c['text']};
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
