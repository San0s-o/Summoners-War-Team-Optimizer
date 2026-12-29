from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

from PySide6.QtCore import QModelIndex, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from desktop_app.domain.presets import Build, BuildStore
from desktop_app.domain.speed_ticks import (
    LEO_LOW_SPD_TICK,
    allowed_spd_ticks,
    max_spd_for_tick,
    min_spd_for_tick,
)
from desktop_app.i18n import tr
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.widgets.def_board import pill_style
from desktop_app.ui.widgets.selection_combos import _NoScrollComboBox
from desktop_app.ui.widgets.unit_slot_card import portrait_pixmap


def short_unit_name(label: str) -> str:
    """"Sylvia (Dark) | lvl 40" -> "Sylvia"."""
    return str(label).rsplit(" (", 1)[0]


class _TeamBox(QFrame):
    """One team: a header with small portraits while closed, its monsters while open."""

    def __init__(self, title: str, size: int):
        super().__init__()
        self.setObjectName("teamBox")
        root = QVBoxLayout(self)
        root.setContentsMargins(dp(5), dp(4), dp(5), dp(4))
        root.setSpacing(dp(4))
        self.head = QPushButton()
        self.head.setObjectName("teamHead")
        self.head.setAccessibleName(title)
        self.head.setCursor(Qt.PointingHandCursor)
        row = QHBoxLayout(self.head)
        row.setContentsMargins(dp(9), 0, dp(7), 0)
        row.setSpacing(dp(6))
        name = QLabel(title)
        name.setObjectName("teamTitle")
        row.addWidget(name, 1)
        self._previews = [QLabel() for _ in range(size)]
        for preview in self._previews:
            row.addWidget(preview)
        self.pill = QLabel()
        self.pill.setStyleSheet(pill_style(_theme.C["orange"]))
        row.addWidget(self.pill, 0, Qt.AlignVCenter)
        for child in self.head.findChildren(QLabel):
            child.setAttribute(Qt.WA_TransparentForMouseEvents)
        root.addWidget(self.head)
        self._content = QWidget()
        self.body = QVBoxLayout(self._content)
        self.body.setContentsMargins(0, 0, 0, dp(3))
        self.body.setSpacing(dp(8))
        root.addWidget(self._content)

    def set_open(self, opened: bool, portraits: List[QPixmap]) -> None:
        self._content.setVisible(opened)
        for preview, portrait in zip(self._previews, portraits):
            preview.setPixmap(portrait)
            preview.setVisible(not opened)


class SingleTeamOrderEditor(QWidget):
    """Teams of the build dialog as an accordion: the open team lists its monsters in turn order."""

    unit_selected: Signal = Signal(object)  # uid (Python int, may exceed 32-bit)
    order_changed: Signal = Signal()  # turn order or SPD tick

    def __init__(
        self,
        mode: str,
        order_teams: List[List[Tuple[int, str]]] | None,
        unit_rows: List[Tuple[int, str]],
        team_size: int,
        order_team_titles: List[str],
        order_turn_effects: List[Dict[int, Dict[str, Any]]],
        order_turn_effect_capabilities: Dict[int, Dict[str, Any]],
        order_speed_leaders: List[int],
        order_speed_lead_pct_by_unit: Dict[int, int],
        order_speed_lead_pct_by_team: List[int],
        show_turn_effect_controls: bool,
        show_speed_lead_controls: bool,
        preset_store: BuildStore,
        unit_icon_fn: Callable[[int], QIcon],
        skill_icon_path: Callable[[str], Path | None] | None = None,
        spd_fn: Callable[[int], int] | None = None,
        colour_fn: Callable[[int], QColor] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._spd_fn = spd_fn or (lambda _uid: 0)
        self._colour_fn = colour_fn or (lambda _uid: QColor(_theme.C["border"]))
        self.mode = mode
        self._preset_store = preset_store
        self._unit_icon_fn = unit_icon_fn
        self._skill_icon_path = skill_icon_path
        self._team_size = max(1, int(team_size))
        self._unit_rows = list(unit_rows)
        self._show_turn_effect_controls = bool(show_turn_effect_controls)
        self._show_speed_lead_controls = bool(show_speed_lead_controls)

        self._order_teams: List[List[Tuple[int, str]]] | None = None
        if order_teams:
            self._order_teams = [
                [(int(uid), str(lbl)) for uid, lbl in team if int(uid) > 0]
                for team in order_teams
                if team
            ]

        self._order_team_titles: List[str] = [str(x) for x in order_team_titles]

        self._order_turn_effects: List[Dict[int, Dict[str, Any]]] = []
        for team_cfg in order_turn_effects:
            cleaned: Dict[int, Dict[str, Any]] = {}
            for uid, cfg in (team_cfg or {}).items():
                ui = int(uid or 0)
                if ui > 0:
                    cleaned[ui] = dict(cfg or {})
            self._order_turn_effects.append(cleaned)

        self._order_turn_effect_capabilities: Dict[int, Dict[str, Any]] = {
            int(uid): dict(cfg or {})
            for uid, cfg in dict(order_turn_effect_capabilities).items()
            if int(uid or 0) > 0
        }
        self._order_speed_leaders: List[int] = [int(uid or 0) for uid in order_speed_leaders]
        self._order_speed_lead_pct_by_unit: Dict[int, int] = {
            int(uid): int(pct or 0)
            for uid, pct in dict(order_speed_lead_pct_by_unit).items()
            if int(uid or 0) > 0 and int(pct or 0) > 0
        }
        self._order_speed_lead_pct_by_team: List[int] = [int(v or 0) for v in order_speed_lead_pct_by_team]

        self._team_order_lists: List[QListWidget] = []
        self._tick_combo_by_unit: Dict[int, QComboBox] = {}  # shown in the editor header of its monster
        self._team_effect_controls: Dict[Tuple[int, int], Tuple[QCheckBox, QCheckBox, QSpinBox]] = {}
        self._team_speed_lead_combo_by_team: Dict[int, QComboBox] = {}
        self._team_speed_lead_pct_spin_by_team: Dict[int, QSpinBox] = {}
        self._syncing_focus_selection = False

        # Team list
        if self._order_teams:
            teams: List[List[Tuple[int, str]]] = [list(t) for t in self._order_teams if t]
        else:
            teams = [
                self._unit_rows[i : i + self._team_size]
                for i in range(0, len(self._unit_rows), self._team_size)
                if self._unit_rows[i : i + self._team_size]
            ]
        self._teams = teams

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(dp(8))
        self._boxes: List[_TeamBox] = []
        for t_idx, team_units in enumerate(teams):
            box = _TeamBox(self.team_title(t_idx), len(team_units))
            box.body.addWidget(self._build_team_list(t_idx, team_units))
            if self._show_speed_lead_controls:
                box.body.addWidget(self._build_speed_lead_page(t_idx, team_units))
            if self._show_turn_effect_controls:
                box.body.addWidget(self._build_turn_effects_page(t_idx, team_units))
            box.head.clicked.connect(lambda _c=False, t=t_idx: self._open_team(t))
            self._boxes.append(box)
            outer.addWidget(box)
        outer.addStretch(1)
        c = _theme.C
        self.setStyleSheet(
            f"QFrame#teamBox {{ background: {c['bg_card']}; border: 1px solid {c['border']}; border-radius: {dp(10)}px; }}"
            f"QPushButton#teamHead {{ background: transparent; border: 1px solid transparent; border-radius: {dp(9)}px;"
            f" min-height: {dp(42)}px; max-height: {dp(42)}px; padding: 0; }}"
            f"QPushButton#teamHead:hover, QPushButton#teamHead:focus {{ background: {c['bg_input']}; }}"
            f"QLabel#teamTitle {{ font-weight: 700; font-size: 12pt; }}"
            f"QListWidget#teamRows {{ background: transparent; border: none; padding: 0; outline: 0; }}"
            f"QListWidget#teamRows::item {{ border: 1px solid transparent; border-radius: {dp(9)}px; padding: 0; margin: 0; }}"
            f"QListWidget#teamRows::item:hover {{ background: {c['bg_input']}; }}"
            f"QListWidget#teamRows::item:selected {{ background: {c['highlight_bg']}; border-color: {c['accent']}; }}"
            f"QLabel#turnBadge {{ background: {c['bg_input']}; color: {c['accent']}; border: 1px solid {c['border']};"
            f" border-radius: {dp(13)}px; font-weight: 700; font-size: 10.5pt; }}"
            f"QLabel#turnName {{ font-weight: 700; font-size: 12pt; }}"
            f"QLabel#turnInfo {{ color: {c['text_dim']}; font-size: 10pt; }}"
            f"QToolButton#turnArrow {{ background: transparent; border: none; color: {c['text_dim']}; font-size: 8pt; padding: 0; }}"
            f"QToolButton#turnArrow:hover {{ color: {c['accent']}; }}"
        )
        if teams:
            self._open_team(0)
            self._refresh_nav_statuses()

    # ── Public API ────────────────────────────

    def team_order_by_lists(self) -> List[List[int]]:
        out: List[List[int]] = []
        for lw in self._team_order_lists:
            row: List[int] = []
            for idx in range(lw.count()):
                it = lw.item(idx)
                uid = int(it.data(Qt.UserRole) or 0) if it else 0
                if uid > 0:
                    row.append(uid)
            out.append(row)
        return out

    def turn_order_by_unit(self) -> Dict[int, int]:
        out: Dict[int, int] = {}
        for lw in self._team_order_lists:
            for idx in range(lw.count()):
                it = lw.item(idx)
                uid = int(it.data(Qt.UserRole) or 0)
                if uid:
                    out[uid] = idx + 1
        return out

    def spd_tick_by_unit(self) -> Dict[int, int]:
        return {uid: int(cmb.currentData() or 0) for uid, cmb in self._tick_combo_by_unit.items()}

    def tick_combo(self, uid: int) -> QComboBox | None:
        return self._tick_combo_by_unit.get(int(uid))

    def select_unit(self, uid: int) -> None:
        """Open the monster's team and mark it, without reporting it back as a user selection."""
        for t_idx, order in enumerate(self.team_order_by_lists()):
            if int(uid) in order:
                self._syncing_focus_selection = True
                try:
                    self._open_team(t_idx)
                    for i, lw in enumerate(self._team_order_lists):
                        lw.setCurrentRow(order.index(int(uid)) if i == t_idx else -1)
                finally:
                    self._syncing_focus_selection = False
                return

    def position_text(self, uid: int) -> str:
        """"Team 1 · Zug 2", without the team if there is only one."""
        for t_idx, order in enumerate(self.team_order_by_lists()):
            if int(uid) in order:
                turn = tr("build.turn", n=order.index(int(uid)) + 1)
                return turn if len(self._team_order_lists) == 1 else f"{self.team_title(t_idx)} · {turn}"
        return ""

    def team_speed_lead_by_lists(self) -> List[int]:
        out: List[int] = []
        for t, _lw in enumerate(self._team_order_lists):
            cmb = self._team_speed_lead_combo_by_team.get(int(t))
            out.append(int(cmb.currentData() or 0) if cmb is not None else 0)
        return out

    def team_speed_lead_pct_by_lists(self) -> List[int]:
        out: List[int] = []
        for t, _lw in enumerate(self._team_order_lists):
            spin = self._team_speed_lead_pct_spin_by_team.get(int(t))
            out.append(int(spin.value()) if spin is not None else 0)
        return out

    def team_turn_effects_by_lists(self) -> List[Dict[int, Dict[str, Any]]]:
        out: List[Dict[int, Dict[str, Any]]] = []
        for t, lw in enumerate(self._team_order_lists):
            row_cfg: Dict[int, Dict[str, Any]] = {}
            for idx in range(lw.count()):
                it = lw.item(idx)
                uid = int(it.data(Qt.UserRole) or 0) if it else 0
                if uid <= 0:
                    continue
                controls = self._team_effect_controls.get((int(t), int(uid)))
                if not controls:
                    continue
                spd_buff_chk, atb_boost_chk, atb_boost_spin = controls
                atb_boost_pct = float(atb_boost_spin.value()) if bool(atb_boost_chk.isChecked()) else 0.0
                applies_spd_buff = bool(spd_buff_chk.isChecked())
                # Explicit "off" entries are kept so callers can tell them apart from "never configured".
                row_cfg[int(uid)] = {
                    "applies_spd_buff": bool(applies_spd_buff),
                    "atb_boost_pct": float(atb_boost_pct),
                    "include_caster": True,
                }
            out.append(row_cfg)
        return out

    def team_title(self, team_index: int) -> str:
        if 0 <= int(team_index) < len(self._order_team_titles):
            title = str(self._order_team_titles[int(team_index)] or "").strip()
            if title:
                return title
        return f"Team {int(team_index) + 1}"

    def capture_speed_lead_uid_state(self) -> Dict[int, int]:
        return {int(t): int(cmb.currentData() or 0) for t, cmb in self._team_speed_lead_combo_by_team.items()}

    def capture_speed_lead_pct_state(self) -> Dict[int, int]:
        return {int(t): int(spin.value() or 0) for t, spin in self._team_speed_lead_pct_spin_by_team.items()}

    def capture_effect_control_state(self) -> Dict[Tuple[int, int], Dict[str, Any]]:
        out: Dict[Tuple[int, int], Dict[str, Any]] = {}
        for key, controls in self._team_effect_controls.items():
            team_idx, uid = int(key[0]), int(key[1])
            spd_chk, atb_chk, atb_spin = controls
            out[(team_idx, uid)] = {
                "applies_spd_buff": bool(spd_chk.isChecked()),
                "atb_boost_enabled": bool(atb_chk.isChecked()),
                "atb_boost_pct": int(atb_spin.value() or 0),
            }
        return out

    def set_spd_tick_for_unit(self, uid: int, tick: int) -> None:
        tick_cmb = self.tick_combo(uid)
        if tick_cmb is not None:
            tick_cmb.setCurrentIndex(max(0, tick_cmb.findData(int(tick))))

    def restore_state(
        self,
        team_orders: List[List[int]],
        team_speed_lead_by_team: Dict[int, int],
        team_speed_lead_pct_by_team: Dict[int, int],
        team_effect_control_state: Dict[Tuple[int, int], Dict[str, Any]],
    ) -> None:
        for lw, uids in zip(self._team_order_lists, team_orders):
            for dest, uid in enumerate(uids):
                row = next(i for i in range(lw.count()) if int(lw.item(i).data(Qt.UserRole) or 0) == uid)
                if row != dest:
                    lw.model().moveRow(QModelIndex(), row, QModelIndex(), dest)
            self._renumber(lw)
        for team_idx, cmb in self._team_speed_lead_combo_by_team.items():
            target_uid = int(team_speed_lead_by_team.get(int(team_idx), 0) or 0)
            idx = cmb.findData(int(target_uid))
            cmb.setCurrentIndex(int(idx) if idx >= 0 else 0)
        for team_idx, spin in self._team_speed_lead_pct_spin_by_team.items():
            val = int(team_speed_lead_pct_by_team.get(int(team_idx), int(spin.value())) or 0)
            spin.setValue(max(int(spin.minimum()), min(int(spin.maximum()), int(val))))
        for key, controls in self._team_effect_controls.items():
            team_idx, uid = int(key[0]), int(key[1])
            raw = dict(team_effect_control_state.get((team_idx, uid), {}) or {})
            spd_chk, atb_chk, atb_spin = controls
            spd_chk.setChecked(bool(raw.get("applies_spd_buff", False)))
            atb_chk.setChecked(bool(raw.get("atb_boost_enabled", False)))
            atb_val = int(raw.get("atb_boost_pct", 0) or 0)
            atb_spin.setValue(max(int(atb_spin.minimum()), min(int(atb_spin.maximum()), int(atb_val))))
        self._refresh_nav_statuses()

    # ── Team switching ────────────────────────────────────────────────────────

    def _open_team(self, team_index: int) -> None:
        for t_idx, box in enumerate(self._boxes):
            box.set_open(t_idx == int(team_index), [self._portrait(uid, 30) for uid in self.team_order_by_lists()[t_idx]])
        lw = self._team_order_lists[int(team_index)]
        if lw.currentRow() < 0 and not self._syncing_focus_selection:
            lw.setCurrentRow(0)  # the editor follows the team that was opened

    def _portrait(self, uid: int, side: int) -> QPixmap:
        return portrait_pixmap(self._unit_icon_fn(uid), self._colour_fn(uid), dp(side))

    def _team_missing_tick(self, team_index: int) -> bool:
        # The off optimizer derives speed from its strategy; ticks are optional there.
        if str(self.mode).strip().lower() == "off_optimizer":
            return False
        if team_index < 0 or team_index >= len(self._team_order_lists):
            return False
        lw = self._team_order_lists[team_index]
        for idx in range(lw.count()):
            it = lw.item(idx)
            uid = int(it.data(Qt.UserRole) or 0) if it else 0
            if uid <= 0:
                continue
            cmb = self.tick_combo(uid)
            if cmb is not None and int(cmb.currentData() or 0) <= 0:
                return True
        return False

    def _team_missing_speed_lead(self, team_index: int) -> bool:
        if not self._show_speed_lead_controls:
            return False
        cmb = self._team_speed_lead_combo_by_team.get(int(team_index))
        if cmb is not None:
            return int(cmb.currentData() or 0) <= 0
        if team_index < 0 or team_index >= len(self._teams):
            return False
        for uid, _label in self._teams[team_index]:
            if int(self._order_speed_lead_pct_by_unit.get(int(uid), 0) or 0) > 0:
                return False
        return True

    def _team_nav_status_text(self, team_index: int) -> str:
        missing_tick = self._team_missing_tick(team_index)
        missing_lead = self._team_missing_speed_lead(team_index)
        if missing_tick and missing_lead:
            return tr("order.status_tick_lead_missing")
        if missing_tick:
            return tr("order.status_tick_missing")
        if missing_lead:
            return tr("order.status_lead_missing")
        return ""

    def _refresh_nav_statuses(self) -> None:
        for t_idx, box in enumerate(getattr(self, "_boxes", [])):
            status = self._team_nav_status_text(t_idx)
            box.pill.setText(status)
            box.pill.setVisible(bool(status))

    # ── UI building ───────────────────────────────────────────────────────────

    def _build_speed_lead_page(
        self, team_index: int, team_units: List[Tuple[int, str]]
    ) -> QWidget:
        page = QWidget()
        row = QHBoxLayout(page)
        row.setContentsMargins(dp(8), 0, dp(8), 0)
        row.setSpacing(dp(6))

        row.addWidget(QLabel("SPD Lead"))

        cmb = _NoScrollComboBox()
        cmb.setMinimumWidth(dp(110))
        cmb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        cmb.addItem("-", 0)
        for uid, label in team_units:
            pct = int(self._order_speed_lead_pct_by_unit.get(int(uid), 0) or 0)
            if pct <= 0:
                continue
            cmb.addItem(f"{short_unit_name(label)} (+{pct}%)", int(uid))
        preferred_uid = (
            int(self._order_speed_leaders[int(team_index)])
            if int(team_index) < len(self._order_speed_leaders)
            else 0
        )
        idx = cmb.findData(int(preferred_uid))
        if idx < 0 and cmb.count() > 1:
            idx = 1
        cmb.setCurrentIndex(max(0, idx))
        cmb.setEnabled(bool(cmb.count() > 1))
        row.addWidget(cmb, 1)

        pct_spin = QSpinBox()
        pct_spin.setMinimum(0)
        pct_spin.setMaximum(100)
        pct_spin.setSuffix("%")
        pct_spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
        pct_spin.setReadOnly(True)
        pct_spin.setMaximumWidth(dp(64))
        preferred_pct = (
            int(self._order_speed_lead_pct_by_team[int(team_index)])
            if int(team_index) < len(self._order_speed_lead_pct_by_team)
            else 0
        )
        if preferred_pct <= 0:
            selected_uid = int(cmb.currentData() or 0)
            preferred_pct = int(self._order_speed_lead_pct_by_unit.get(int(selected_uid), 0) or 0)
        pct_spin.setValue(max(0, min(100, int(preferred_pct))))
        row.addWidget(pct_spin)

        def _sync_pct(_idx: int, _cmb: QComboBox = cmb, _spin: QSpinBox = pct_spin) -> None:
            sel_uid = int(_cmb.currentData() or 0)
            known_pct = int(self._order_speed_lead_pct_by_unit.get(int(sel_uid), 0) or 0)
            _spin.setValue(max(0, min(100, int(known_pct))))
            self._refresh_nav_statuses()

        cmb.currentIndexChanged.connect(_sync_pct)
        self._team_speed_lead_combo_by_team[int(team_index)] = cmb
        self._team_speed_lead_pct_spin_by_team[int(team_index)] = pct_spin
        return page

    def _build_turn_effects_page(
        self, team_idx: int, team_units: List[Tuple[int, str]]
    ) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(dp(8), 0, dp(8), 0)
        layout.setSpacing(dp(3))

        sorted_units = self._sorted_team_units(team_units)
        has_any = False
        for uid, label, _spd_tick, _min_spd in sorted_units:
            capability_cfg = dict(self._order_turn_effect_capabilities.get(int(uid), {}) or {})
            can_spd_buff = bool(capability_cfg.get("has_spd_buff", False))
            can_atb_boost = bool(capability_cfg.get("has_atb_boost", False))
            if not can_spd_buff and not can_atb_boost:
                continue

            team_effect_cfg = (
                dict(self._order_turn_effects[team_idx])
                if team_idx < len(self._order_turn_effects)
                else {}
            )
            effect_cfg = dict(team_effect_cfg.get(int(uid), {}) or {})
            effect_spd_buff = bool(effect_cfg.get("applies_spd_buff", False))
            effect_atb_boost_pct = int(float(effect_cfg.get("atb_boost_pct", 0.0) or 0.0))
            max_atb_boost_pct = int(capability_cfg.get("max_atb_boost_pct", 0) or 0) or 100
            spd_buff_icon_file = str(capability_cfg.get("spd_buff_skill_icon", "") or "")
            atb_boost_icon_file = str(capability_cfg.get("atb_boost_skill_icon", "") or "")

            unit_row = QHBoxLayout()
            unit_row.setSpacing(dp(4))
            icon_lbl = QLabel()
            icon = self._unit_icon_fn(uid)
            if not icon.isNull():
                icon_lbl.setPixmap(icon.pixmap(dp(34), dp(34)))
            unit_row.addWidget(icon_lbl)
            name_lbl = QLabel(short_unit_name(label))
            name_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            unit_row.addWidget(name_lbl, 1)

            spd_buff_chk, atb_boost_chk, atb_boost_spin = self._create_turn_effect_controls(
                int(team_idx), int(uid),
                effect_spd_buff, can_spd_buff, spd_buff_icon_file,
                effect_atb_boost_pct, can_atb_boost, atb_boost_icon_file,
                max_atb_boost_pct,
            )
            if can_spd_buff:
                unit_row.addWidget(spd_buff_chk)
            if can_atb_boost:
                unit_row.addWidget(atb_boost_chk)
                unit_row.addWidget(atb_boost_spin)

            layout.addLayout(unit_row)
            has_any = True

        if not has_any:
            layout.addWidget(QLabel("–"))

        return page

    # ── Private: DnD list ─────────────────────────────────────────────────────

    def _sorted_team_units(
        self, team_units: List[Tuple[int, str]]
    ) -> List[Tuple[int, str, int, int]]:
        sortable: List[Tuple[int, int, int, str, int, int]] = []
        for pos, (uid, label) in enumerate(team_units):
            builds = self._preset_store.get_unit_builds(self.mode, uid)
            b0 = builds[0] if builds else Build.default_any()
            turn = int(getattr(b0, "turn_order", 0) or 0)
            key = int(pos) if self._order_teams is not None else (turn if turn > 0 else 999)
            spd_tick = int(getattr(b0, "spd_tick", 0) or 0)
            min_cfg = dict(getattr(b0, "min_stats", {}) or {})
            min_spd_val = int(min_cfg.get("SPD", 0) or 0) or int(min_cfg.get("SPD_NO_BASE", 0) or 0)
            sortable.append((key, pos, uid, label, spd_tick, min_spd_val))
        sortable.sort(key=lambda x: (x[0], x[1]))
        return [(uid, label, spd_tick, min_spd_val) for _, _, uid, label, spd_tick, min_spd_val in sortable]

    def _create_spd_tick_combo(self, uid: int, spd_tick: int) -> None:
        tick_cmb = _NoScrollComboBox(self)
        tick_cmb.hide()  # until the monster's editor page takes it
        tick_cmb.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        tick_cmb.addItem(tr("build.no_tick"), 0)
        for tick in allowed_spd_ticks(self.mode):
            tick_i = int(tick)
            if str(self.mode).strip().lower() != "rta" and tick_i == int(LEO_LOW_SPD_TICK):
                low_max = int(max_spd_for_tick(tick_i, self.mode) or 0)
                threshold = int(low_max + 1) if low_max > 0 else 130
                tick_cmb.addItem(f"Tick 11 (<{threshold})", tick_i)
                continue
            spd_bp = min_spd_for_tick(tick_i, self.mode)
            tick_cmb.addItem(f"Tick {tick_i} (>={spd_bp})", tick_i)
        idx = tick_cmb.findData(int(spd_tick))
        tick_cmb.setCurrentIndex(idx if idx >= 0 else 0)
        tick_cmb.setToolTip(tr("tooltip.spd_tick"))
        tick_cmb.currentIndexChanged.connect(lambda _index: self._on_tick_changed())
        self._tick_combo_by_unit[int(uid)] = tick_cmb

    def _style_effect_checkbox(self, chk: QCheckBox, fallback_text: str) -> None:
        c = _theme.C
        chk.setMinimumWidth(dp(54))
        chk.setStyleSheet(
            "QCheckBox { spacing: 5px; font-weight: bold; }"
            f"QCheckBox::indicator {{ width: {dp(18)}px; height: {dp(18)}px; }}"
            f"QCheckBox::indicator:unchecked {{ border: 1px solid {c['border']}; border-radius: {dp(4)}px; background: {c['bg_input']}; }}"
            f"QCheckBox::indicator:checked {{ border: 1px solid {c['green']}; border-radius: {dp(4)}px; background: {c['green']}; }}"
        )

        def _sync_text(checked: bool) -> None:
            chk.setText(("✓" if checked else "✕") if fallback_text else ("✓" if checked else "✕"))

        _sync_text(bool(chk.isChecked()))
        chk.toggled.connect(_sync_text)

    def _create_turn_effect_controls(
        self,
        team_idx: int,
        uid: int,
        effect_spd_buff: bool,
        can_spd_buff: bool,
        spd_buff_icon_file: str,
        effect_atb_boost_pct: int,
        can_atb_boost: bool,
        atb_boost_icon_file: str,
        max_atb_boost_pct: int,
    ) -> Tuple[QCheckBox, QCheckBox, QSpinBox]:
        if can_spd_buff:
            spd_buff_chk = QCheckBox()
            _skill_icon = self._load_skill_icon(spd_buff_icon_file)
            if _skill_icon:
                spd_buff_chk.setIcon(_skill_icon)
                spd_buff_chk.setIconSize(QSize(dp(20), dp(20)))
            else:
                spd_buff_chk.setText("S")
            spd_buff_chk.setChecked(bool(effect_spd_buff))
            self._style_effect_checkbox(spd_buff_chk, "S")
            spd_buff_chk.setToolTip(tr("tooltip.effect_spd_buff"))
        else:
            spd_buff_chk = QCheckBox()
            spd_buff_chk.setChecked(False)
            spd_buff_chk.setVisible(False)

        if can_atb_boost:
            atb_boost_chk = QCheckBox()
            _atb_icon = self._load_skill_icon(atb_boost_icon_file)
            if _atb_icon:
                atb_boost_chk.setIcon(_atb_icon)
                atb_boost_chk.setIconSize(QSize(dp(20), dp(20)))
            else:
                atb_boost_chk.setText("A")
            atb_boost_chk.setChecked(bool(effect_atb_boost_pct > 0))
            self._style_effect_checkbox(atb_boost_chk, "A")
            atb_boost_chk.setToolTip(tr("tooltip.effect_atb_boost"))
            atb_boost_spin = QSpinBox()
            atb_boost_spin.setMinimum(0)
            atb_boost_spin.setMaximum(int(max_atb_boost_pct))
            atb_boost_spin.setSingleStep(5)
            atb_boost_spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
            atb_boost_spin.setSuffix("%")
            atb_boost_spin.setMaximumWidth(dp(56))
            if int(effect_atb_boost_pct) > 0:
                atb_boost_spin.setValue(min(int(effect_atb_boost_pct), int(max_atb_boost_pct)))
            else:
                atb_boost_spin.setValue(min(30, int(max_atb_boost_pct)))
            atb_boost_spin.setEnabled(bool(atb_boost_chk.isChecked()))
            atb_boost_chk.toggled.connect(lambda checked, spin=atb_boost_spin: spin.setEnabled(bool(checked)))
        else:
            atb_boost_chk = QCheckBox()
            atb_boost_chk.setChecked(False)
            atb_boost_chk.setVisible(False)
            atb_boost_spin = QSpinBox()
            atb_boost_spin.setValue(0)
            atb_boost_spin.setVisible(False)

        self._team_effect_controls[(int(team_idx), int(uid))] = (spd_buff_chk, atb_boost_chk, atb_boost_spin)
        return spd_buff_chk, atb_boost_chk, atb_boost_spin

    def _create_team_row_widget(self, team_idx: int, uid: int, label: str) -> QWidget:
        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(dp(8), dp(5), dp(8), dp(5))
        row_layout.setSpacing(dp(9))
        badge = QLabel()
        badge.setObjectName("turnBadge")
        badge.setFixedSize(dp(26), dp(26))
        badge.setAlignment(Qt.AlignCenter)
        badge.setToolTip(tr("order.turn_badge"))
        row_layout.addWidget(badge)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(self._portrait(uid, 44))
        row_layout.addWidget(icon_lbl)
        info_col = QVBoxLayout()
        info_col.setSpacing(0)
        info_col.addStretch(1)
        name_lbl = QLabel(short_unit_name(label))
        name_lbl.setObjectName("turnName")
        name_lbl.setToolTip(str(label))
        info = QLabel()
        info.setObjectName("turnInfo")
        for lbl in (name_lbl, info):
            lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            info_col.addWidget(lbl)
        info_col.addStretch(1)
        row_layout.addLayout(info_col, 1)
        arrows = QVBoxLayout()
        arrows.setSpacing(0)
        for arrow, delta, tip in (("▲", -1, "order.move_up"), ("▼", 1, "order.move_down")):
            btn = QToolButton()
            btn.setObjectName("turnArrow")
            btn.setText(arrow)
            btn.setToolTip(tr(tip))
            btn.setFixedSize(dp(24), dp(20))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, t=int(team_idx), u=int(uid), d=delta: self._move_unit(t, u, d))
            arrows.addWidget(btn)
        row_layout.addLayout(arrows)
        return row_widget

    def _build_team_list(self, team_idx: int, team_units: List[Tuple[int, str]]) -> QListWidget:
        lw = QListWidget()
        lw.setObjectName("teamRows")
        lw.setToolTip(tr("order.turn_hint"))
        lw.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        lw.setSpacing(0)
        lw.setDragDropMode(QAbstractItemView.InternalMove)
        lw.setDefaultDropAction(Qt.MoveAction)
        lw.setSelectionMode(QAbstractItemView.SingleSelection)
        lw.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sorted_units = self._sorted_team_units(team_units)
        lw.setFixedHeight(len(sorted_units) * dp(56) + dp(4))
        for uid, label, spd_tick, _min_spd in sorted_units:
            if int(uid) not in self._tick_combo_by_unit:
                self._create_spd_tick_combo(int(uid), int(spd_tick))
            it = QListWidgetItem()
            it.setData(Qt.UserRole, int(uid))
            lw.addItem(it)
            it.setSizeHint(QSize(0, dp(56)))
            lw.setItemWidget(it, self._create_team_row_widget(int(team_idx), int(uid), label))
        self._team_order_lists.append(lw)
        model = lw.model()
        for sig in (model.rowsMoved, model.rowsInserted, model.layoutChanged):
            sig.connect(lambda *_a, _lw=lw: QTimer.singleShot(0, lambda: self._renumber(_lw)))
        self._renumber(lw)
        lw.currentItemChanged.connect(
            lambda current, _prev, _lw=lw: self._on_team_list_item_changed(_lw, current)
        )
        return lw

    def _renumber(self, lw: QListWidget) -> None:
        for row in range(lw.count()):
            widget = lw.itemWidget(lw.item(row))
            badge = widget.findChild(QLabel, "turnBadge") if widget is not None else None
            if badge is None:
                continue
            badge.setText(str(row + 1))
            uid = int(lw.item(row).data(Qt.UserRole) or 0)
            spd, tick = self._spd_fn(uid), self.spd_tick_by_unit().get(uid, 0)
            parts = [tr("build.turn", n=row + 1)] + ([f"{spd} SPD"] if spd else []) + ([f"Tick {tick}"] if tick else [])
            widget.findChild(QLabel, "turnInfo").setText(" · ".join(parts))
        self.order_changed.emit()

    def _move_unit(self, team_idx: int, uid: int, delta: int) -> None:
        lw = self._team_order_lists[int(team_idx)]
        rows = [int(lw.item(i).data(Qt.UserRole) or 0) for i in range(lw.count())]
        row = rows.index(int(uid))
        dest = row + int(delta)
        if not 0 <= dest < lw.count():
            return
        # moveRow keeps the row widgets (takeItem/insertItem would delete them); "before row" semantics.
        lw.model().moveRow(QModelIndex(), row, QModelIndex(), dest + 1 if delta > 0 else dest)
        lw.setCurrentRow(dest)
        self._renumber(lw)

    def _on_tick_changed(self) -> None:
        for lw in self._team_order_lists:
            self._renumber(lw)
        self._refresh_nav_statuses()

    def _on_team_list_item_changed(
        self, source_list: QListWidget, current: QListWidgetItem | None
    ) -> None:
        if self._syncing_focus_selection:
            return
        if source_list not in self._team_order_lists:
            return
        if current is None:
            return
        uid = int(current.data(Qt.UserRole) or 0)
        if uid <= 0:
            return
        self._syncing_focus_selection = True
        try:
            for lw in self._team_order_lists:
                if lw is source_list:
                    continue
                if lw.currentRow() >= 0:
                    lw.setCurrentRow(-1)
                lw.clearSelection()
            self.unit_selected.emit(int(uid))
        finally:
            self._syncing_focus_selection = False

    def _load_skill_icon(self, icon_filename: str) -> QIcon | None:
        if not icon_filename or not self._skill_icon_path:
            return None
        path = self._skill_icon_path(icon_filename)
        if path is None:
            return None
        pix = QPixmap(str(path))
        if pix.isNull():
            return None
        return QIcon(pix)
