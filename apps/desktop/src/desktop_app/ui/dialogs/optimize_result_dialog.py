from __future__ import annotations

from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QSize, Qt, QSignalBlocker
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLayout,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from desktop_app.domain.artifact_effects import artifact_effect_text, ARTIFACT_MAIN_FOCUS_BY_EFFECT_ID
from desktop_app.domain.models import Artifact, Rune, projected_mainstat_value
from desktop_app.domain.presets import EFFECT_ID_TO_MAINSTAT_KEY, SET_NAMES
from desktop_app.engine.efficiency import rune_efficiency
from desktop_app.engine.greedy_optimizer import GreedyUnitResult
from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp
from desktop_app.ui import theme as _theme
from desktop_app.ui.siege_cards_widget import _artifact_quality_tier, _artifact_type_icon


def _stat_label_tr(key: str) -> str:
    card_lbl = tr("card_stat." + key)
    if not str(card_lbl).startswith("card_stat."):
        return str(card_lbl)
    return tr("stat." + key)


def _artifact_kind_label(type_id: int) -> str:
    if type_id == 1:
        return tr("artifact.attribute")
    if type_id == 2:
        return tr("artifact.type")
    return str(type_id)


def _artifact_effect_text(effect_id: int, value: int | float | str) -> str:
    return artifact_effect_text(effect_id, value, fallback_prefix="Effekt")


class OptimizeResultDialog(QDialog):
    def __init__(
        self,
        parent: QWidget,
        title: str,
        summary: str,
        results: List[GreedyUnitResult],
        rune_lookup: Dict[int, Rune],
        artifact_lookup: Dict[int, Artifact],
        unit_label_fn: Callable[[int], str],
        unit_icon_fn: Callable[[int], QIcon],
        unit_spd_fn: Callable[[int, List[int], Dict[int, Dict[int, int]], Dict[int, Dict[int, int]]], int],
        unit_stats_fn: Callable[[int, List[int], Dict[int, Dict[int, int]], Dict[int, Dict[int, int]]], Dict[str, int]],
        set_icon_fn: Callable[[int], QIcon],
        unit_base_stats_fn: Callable[[int], Dict[str, int]],
        unit_leader_bonus_fn: Callable[[int, List[int]], Dict[str, int]],
        unit_totem_bonus_fn: Callable[[int], Dict[str, int]],
        unit_team_index: Optional[Dict[int, int]] = None,
        unit_display_order: Optional[Dict[int, int]] = None,
        mode_rune_owner: Optional[Dict[int, int]] = None,
        team_header_by_index: Optional[Dict[int, str]] = None,
        group_size: int = 3,
        baseline_runes_by_unit: Optional[Dict[int, Dict[int, int]]] = None,
        baseline_artifacts_by_unit: Optional[Dict[int, Dict[int, int]]] = None,
        show_extra_info: bool = True,
    ):
        super().__init__(parent)
        self.setWindowFlags(self.windowFlags() | Qt.WindowMaximizeButtonHint | Qt.WindowMinimizeButtonHint)
        self.setWindowTitle(title)
        self.setMinimumSize(dp(800), dp(500))
        self.setWindowState(Qt.WindowMaximized)
        c = _theme.C
        self.setStyleSheet(
            f"""
            QLabel, QComboBox, QCheckBox, QPushButton, QListWidget#ResultMembers,
            QTableWidget#ResultStatTable, QTableWidget#ResultStatTable QHeaderView {{ font-size: 13pt; }}
            QLabel#ResultTitle {{ font-size: 21pt; font-weight: 700; }}
            QLabel#ResultSectionTitle {{ font-size: 16pt; font-weight: 700; }}
            QLabel#ResultSecondary {{ color: {c['text_dim']}; }}
            QLabel#ResultError {{ color: {c['red']}; font-weight: 700; }}
            QFrame#ResultRoster, QFrame#ResultStats, QFrame#runeCard, QFrame#artifactCard {{
                border-radius: {dp(6)}px;
                background: {c['card_bg']};
            }}
            QFrame#runeCard, QFrame#artifactCard {{ background: {c['bg_mid']}; }}
            QListWidget#ResultMembers {{
                background: transparent;
                border: none;
            }}
            QListWidget#ResultMembers::item {{
                margin: 0 {dp(4)}px 0 0;
                padding: {dp(3)}px {dp(8)}px;
                color: {c['text']};
                background: {c['bg_mid']};
            }}
            QListWidget#ResultMembers::item:hover {{ background: {c['bg']}; }}
            QListWidget#ResultMembers::item:selected {{
                color: {c['text']};
                background: {c['highlight_bg']};
                border-bottom: {dp(2)}px solid {c['accent']};
            }}
            QTableWidget#ResultStatTable {{ background: {c['card_bg']}; border: 0; }}
            QTableWidget#ResultStatTable::item {{
                padding: {dp(4)}px {dp(6)}px;
                border-bottom: 1px solid {c['border']};
            }}
            QTableWidget#ResultStatTable QHeaderView::section {{
                background: {c['card_bg']};
                color: {c['text_dim']};
                border: none;
                border-bottom: 1px solid {c['border']};
                padding: {dp(4)}px {dp(6)}px;
            }}
            """
        )

        self._results = list(results)
        self._results_by_key: Dict[int, GreedyUnitResult] = {
            int(idx): r for idx, r in enumerate(self._results)
        }
        self._unit_label_fn = unit_label_fn
        self._unit_icon_fn = unit_icon_fn
        self._unit_spd_fn = unit_spd_fn
        self._unit_stats_fn = unit_stats_fn
        self._set_icon_fn = set_icon_fn
        self._unit_base_stats_fn = unit_base_stats_fn
        self._unit_leader_bonus_fn = unit_leader_bonus_fn
        self._unit_totem_bonus_fn = unit_totem_bonus_fn
        self._unit_team_index = unit_team_index or {}
        self._unit_display_order = unit_display_order or {}
        self._rune_lookup = rune_lookup
        self._artifact_lookup = artifact_lookup
        self._mode_rune_owner = mode_rune_owner or {}
        self._team_header_by_index = dict(team_header_by_index or {})
        self._group_size = max(1, int(group_size))
        self._baseline_runes_by_unit: Dict[int, Dict[int, int]] = {
            int(uid): {int(slot): int(rid) for slot, rid in dict(by_slot or {}).items()}
            for uid, by_slot in dict(baseline_runes_by_unit or {}).items()
            if int(uid or 0) > 0
        }
        self._baseline_artifacts_by_unit: Dict[int, Dict[int, int]] = {
            int(uid): {int(t): int(aid) for t, aid in dict(by_type or {}).items()}
            for uid, by_type in dict(baseline_artifacts_by_unit or {}).items()
            if int(uid or 0) > 0
        }
        self._has_baseline_compare = bool(self._baseline_runes_by_unit or self._baseline_artifacts_by_unit)
        self._show_extra_info = bool(show_extra_info)
        self._compare_checkbox: QCheckBox | None = None
        self.saved = False
        self._current_key: int | None = None
        self._teams = dict(self._grouped_results())
        self._rune_grid: QGridLayout | None = None
        self._rune_cards: list[QWidget] = []
        self._rune_columns = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(dp(20), dp(14), dp(20), dp(12))
        root.setSpacing(dp(12))
        header = QHBoxLayout()
        title_lbl = QLabel(title)
        title_lbl.setObjectName("ResultTitle")
        header.addWidget(title_lbl, 1)

        if self._has_baseline_compare and self._show_extra_info:
            self._compare_checkbox = QCheckBox(tr("result.compare_before_after"))
            self._compare_checkbox.toggled.connect(self._on_compare_toggle)
            header.addWidget(self._compare_checkbox)
        root.addLayout(header)

        run_details = None
        if summary:
            first_line, _, remainder = summary.strip().partition("\n")
            summary_row = QHBoxLayout()
            lbl = QLabel(first_line)
            lbl.setTextFormat(Qt.PlainText)
            lbl.setObjectName("ResultSecondary")
            lbl.setWordWrap(True)
            summary_row.addWidget(lbl, 1)
            if remainder.strip():
                run_details = QLabel(remainder.strip())
                run_details.setWordWrap(True)
                run_details.setTextFormat(Qt.PlainText)
                run_details.setTextInteractionFlags(Qt.TextSelectableByMouse)
                run_details.hide()
                toggle = QPushButton(tr("result.run_details"))
                toggle.setProperty("ghost", True)
                toggle.setCheckable(True)
                toggle.toggled.connect(run_details.setVisible)
                summary_row.addWidget(toggle)
            root.addLayout(summary_row)

        roster = QFrame()
        roster.setObjectName("ResultRoster")
        roster_layout = QHBoxLayout(roster)
        roster_layout.setContentsMargins(dp(8), dp(8), dp(8), dp(6))
        roster_layout.setSpacing(dp(10))
        self.team_picker = QComboBox()
        self.team_picker.setAccessibleName(tr("label.team"))
        self.team_picker.setMaximumWidth(dp(220))
        for team_index in self._teams:
            fallback = f"{tr('label.team')} {team_index + 1}"
            self.team_picker.addItem(self._team_header_by_index.get(team_index, fallback), team_index)
        self.team_picker.setVisible(len(self._teams) > 1)
        roster_layout.addWidget(self.team_picker)
        self.members = QListWidget()
        self.members.setObjectName("ResultMembers")
        self.members.setAccessibleName(tr("label.team"))
        self.members.setFlow(QListView.LeftToRight)
        self.members.setWrapping(False)
        self.members.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.members.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.members.setIconSize(QSize(dp(64), dp(64)))
        member_height = max(self.members.iconSize().height(), self.members.fontMetrics().lineSpacing() * 2) + dp(12)
        self._member_size = QSize(dp(232), member_height)
        self.members.setFixedHeight(member_height + dp(16))
        roster_layout.addWidget(self.members, 1)
        roster.setVisible(bool(self._teams))
        root.addWidget(roster)
        self.team_picker.currentIndexChanged.connect(self._select_team)
        self.members.currentItemChanged.connect(self._select_member)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.scroll.setFrameShape(QFrame.NoFrame)
        contents = QWidget()
        content_layout = QVBoxLayout(contents)
        content_layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        content_layout.setContentsMargins(0, 0, dp(4), 0)
        content_layout.setSpacing(dp(12))
        if run_details is not None:
            content_layout.addWidget(run_details)
        self.detail_layout = QBoxLayout(QBoxLayout.LeftToRight)
        self.detail_layout.setSpacing(dp(16))
        content_layout.addLayout(self.detail_layout)
        content_layout.addStretch(1)
        self.scroll.setWidget(contents)
        root.addWidget(self.scroll, 1)
        self._select_team()

        btn_bar = QHBoxLayout()
        self.btn_save = QPushButton(tr("btn.save"))
        self.btn_save.setProperty("primary", True)
        self.btn_save.clicked.connect(self._on_save)
        btn_bar.addWidget(self.btn_save)
        btn_bar.addStretch()
        btn_close = QPushButton(tr("btn.close"))
        btn_close.clicked.connect(self.reject)
        btn_bar.addWidget(btn_close)
        root.addLayout(btn_bar)

    @staticmethod
    def _team_loadout(team: list[tuple[int, GreedyUnitResult]]) -> tuple[
        list[int], dict[int, dict[int, int]], dict[int, dict[int, int]]
    ]:
        return (
            [result.unit_id for _, result in team],
            {result.unit_id: result.runes_by_slot or {} for _, result in team},
            {result.unit_id: result.artifacts_by_type or {} for _, result in team},
        )

    def _select_team(self, _index: int = 0) -> None:
        team = self._teams.get(self.team_picker.currentData(), [])
        team_ids, runes, artifacts = self._team_loadout(team)
        with QSignalBlocker(self.members):
            self.members.clear()
            for key, result in team:
                label = self._unit_label_fn(result.unit_id)
                name = label.split(" | ", 1)[0].rsplit(" (", 1)[0]
                name = self.members.fontMetrics().elidedText(name, Qt.ElideRight, dp(140))
                if result.ok:
                    speed = self._unit_spd_fn(result.unit_id, team_ids, runes, artifacts)
                    detail = f"{tr('card_stat.SPD')} {speed}" if speed else f"{tr('card_stat.SPD')} ?"
                else:
                    detail = tr("label.error")
                    label = f"{label}\n{result.message}".strip()
                item = QListWidgetItem(self._unit_icon_fn(result.unit_id), f"{name}\n{detail}")
                item.setData(Qt.UserRole, key)
                item.setSizeHint(self._member_size)
                item.setToolTip(label)
                self.members.addItem(item)
            self.members.setCurrentRow(0)
        self.members.horizontalScrollBar().setValue(0)
        self._select_member(self.members.currentItem())

    def _select_member(self, item: QListWidgetItem | None, _previous=None) -> None:
        self._render_details(item.data(Qt.UserRole) if item else None)
        self.scroll.verticalScrollBar().setValue(0)

    def _grouped_results(self) -> List[Tuple[int, List[Tuple[int, GreedyUnitResult]]]]:
        indexed = [(int(idx), r) for idx, r in enumerate(self._results)]
        if not self._unit_team_index:
            out: List[Tuple[int, List[Tuple[int, GreedyUnitResult]]]] = []
            team_count = (len(indexed) + self._group_size - 1) // self._group_size
            for team_idx in range(team_count):
                start = int(team_idx * self._group_size)
                end = int((team_idx + 1) * self._group_size)
                out.append((team_idx, indexed[start:end]))
            return out

        grouped: Dict[int, List[Tuple[int, GreedyUnitResult]]] = {}
        for key, r in indexed:
            t = int(self._unit_team_index.get(int(r.unit_id), 0))
            grouped.setdefault(t, []).append((int(key), r))
        out = []
        for team_idx in sorted(grouped.keys()):
            arr = grouped[team_idx]
            arr.sort(key=lambda pair: (self._unit_display_order.get(int(pair[1].unit_id), 10000), int(pair[0])))
            out.append((team_idx, arr))
        return out

    def _render_details(self, result_key: int | None) -> None:
        self._current_key = result_key
        self._rune_grid = None
        self._rune_cards = []
        self._rune_columns = 0

        while self.detail_layout.count():
            child = self.detail_layout.takeAt(0).widget()
            if child is not None:
                child.setParent(None)
                child.deleteLater()

        result = self._results_by_key.get(result_key)
        if result is None or not result.ok:
            state = QWidget()
            layout = QVBoxLayout(state)
            layout.setContentsMargins(dp(10), dp(8), dp(10), dp(8))
            text = self._unit_label_fn(result.unit_id) if result is not None else tr("dlg.no_result")
            title = QLabel(text)
            title.setObjectName("ResultSectionTitle")
            title.setTextFormat(Qt.PlainText)
            title.setWordWrap(True)
            layout.addWidget(title)
            if result is not None:
                label = QLabel(result.message or tr("label.error"))
                label.setObjectName("ResultError")
                label.setTextFormat(Qt.PlainText)
                label.setWordWrap(True)
                layout.addWidget(label)
            self.detail_layout.addWidget(state)
            return

        unit_id = result.unit_id
        team = self._teams[self.team_picker.currentData()]
        team_unit_ids, runes_by_unit, artifacts_by_unit = self._team_loadout(team)
        total_stats = self._unit_stats_fn(unit_id, team_unit_ids, runes_by_unit, artifacts_by_unit)
        before_stats = None
        if self._compare_enabled() and (
            self._baseline_runes_by_unit.get(unit_id) or self._baseline_artifacts_by_unit.get(unit_id)
        ):
            before_stats = self._unit_stats_fn(
                unit_id,
                team_unit_ids,
                self._baseline_runes_by_unit,
                self._baseline_artifacts_by_unit,
            )

        stats = self._build_stats_tab(
            unit_id, result,
            self._unit_base_stats_fn(unit_id),
            total_stats,
            self._unit_leader_bonus_fn(unit_id, team_unit_ids),
            self._unit_totem_bonus_fn(unit_id),
            before_stats=before_stats,
        )
        self.detail_layout.addWidget(stats, 1, Qt.AlignTop)

        if result.runes_by_slot or result.artifacts_by_type:
            equipment = QWidget()
            layout = QVBoxLayout(equipment)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(dp(14))
            if result.runes_by_slot:
                layout.addWidget(self._build_runes_tab(result))
            if result.artifacts_by_type:
                layout.addWidget(self._build_artifacts_tab(result))
            self.detail_layout.addWidget(equipment, 2, Qt.AlignTop)
        self._reflow_details()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "detail_layout"):
            self._reflow_details()

    def _reflow_details(self) -> None:
        wide = self.width() >= dp(1000)
        self.detail_layout.setDirection(QBoxLayout.LeftToRight if wide else QBoxLayout.TopToBottom)
        columns = 2 if self.width() < dp(1260) else 3
        grid = self._rune_grid
        if grid is None or columns == self._rune_columns:
            return
        self._rune_columns = columns
        while grid.count():
            grid.takeAt(0)
        for column in range(3):
            grid.setColumnStretch(column, int(column < columns))
        for index, card in enumerate(self._rune_cards):
            grid.addWidget(card, index // columns, index % columns)

    @staticmethod
    def _section(title: str, *, frame_name: str = "") -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        if frame_name:
            frame.setObjectName(frame_name)
        layout = QVBoxLayout(frame)
        inset = dp(12) if frame_name else 0
        layout.setContentsMargins(inset, inset, inset, inset)
        layout.setSpacing(dp(8))
        label = QLabel(title)
        label.setObjectName("ResultSectionTitle")
        label.setTextFormat(Qt.PlainText)
        layout.addWidget(label)
        return frame, layout

    def _build_stats_tab(
        self,
        unit_id: int,
        result: GreedyUnitResult,
        base_stats: Dict[str, int],
        total_stats: Dict[str, int],
        leader_bonus: Dict[str, int],
        totem_bonus: Dict[str, int],
        before_stats: Optional[Dict[str, int]] = None,
    ) -> QWidget:
        w, v = self._section(tr("result.stats_heading"), frame_name="ResultStats")
        heading = QHBoxLayout()
        icon = self._unit_icon_fn(unit_id)
        if not icon.isNull():
            portrait = QLabel()
            portrait.setPixmap(icon.pixmap(dp(60), dp(60)))
            heading.addWidget(portrait)
        subtitle = QLabel(self._unit_label_fn(unit_id))
        subtitle.setObjectName("ResultSecondary")
        subtitle.setTextFormat(Qt.PlainText)
        subtitle.setWordWrap(True)
        heading.addWidget(subtitle, 1)
        v.addLayout(heading)

        if self._show_extra_info:
            rune_ids = list((result.runes_by_slot or {}).values())
            eff_values = [rune_efficiency(r) for rid in rune_ids if (r := self._rune_lookup.get(int(rid)))]
            if eff_values:
                avg_eff = sum(eff_values) / len(eff_values)
                eff_lbl = QLabel(tr("result.avg_rune_eff", eff=f"{avg_eff:.2f}"))
            else:
                eff_lbl = QLabel(tr("result.avg_rune_eff_none"))
            eff_lbl.setTextFormat(Qt.RichText)
            eff_lbl.setStyleSheet(f"color: {_theme.C['text_dim']};")
            v.addWidget(eff_lbl)

        stat_keys = ["HP", "ATK", "DEF", "SPD", "CR", "CD", "RES", "ACC"]
        has_leader = any(leader_bonus.get(k, 0) != 0 for k in stat_keys)
        has_totem = any(totem_bonus.get(k, 0) != 0 for k in stat_keys)
        table = QTableWidget()
        table.setObjectName("ResultStatTable")
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.NoSelection)
        table.setShowGrid(False)
        table.verticalHeader().setVisible(False)
        table.setRowCount(len(stat_keys))

        if before_stats is not None:
            table.setColumnCount(4)
            table.setHorizontalHeaderLabels(
                [tr("header.stat"), tr("header.before"), tr("header.after"), tr("header.delta")]
            )
            for i, key in enumerate(stat_keys):
                before_val = int(before_stats.get(key, 0) or 0)
                after_val = int(total_stats.get(key, 0) or 0)
                delta = int(after_val - before_val)
                delta_text = f"+{delta}" if delta > 0 else str(delta)
                table.setItem(i, 0, QTableWidgetItem(_stat_label_tr(key)))
                it_before = QTableWidgetItem(str(before_val))
                it_before.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                table.setItem(i, 1, it_before)
                it_after = QTableWidgetItem(str(after_val))
                it_after.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                table.setItem(i, 2, it_after)
                it_delta = QTableWidgetItem(delta_text)
                it_delta.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if delta > 0:
                    it_delta.setForeground(QColor("#2ecc71"))
                elif delta < 0:
                    it_delta.setForeground(QColor("#e74c3c"))
                else:
                    it_delta.setForeground(QColor("#aaaaaa"))
                table.setItem(i, 3, it_delta)
        else:
            headers = [tr("header.stat"), tr("header.base"), tr("header.runes")]
            if has_totem:
                headers.append(tr("header.totem"))
            if has_leader:
                headers.append(tr("header.leader"))
            headers.append(tr("header.total"))
            table.setColumnCount(len(headers))
            table.setHorizontalHeaderLabels(headers)

            total_col = len(headers) - 1
            leader_col = total_col - 1 if has_leader else -1
            totem_col = 3 if has_totem else -1
            runes_col = 2

            for i, key in enumerate(stat_keys):
                base = base_stats.get(key, 0)
                total = total_stats.get(key, 0)
                lead = leader_bonus.get(key, 0)
                totem = totem_bonus.get(key, 0)
                rune_bonus = total - base - lead - totem
                table.setItem(i, 0, QTableWidgetItem(_stat_label_tr(key)))
                it_b = QTableWidgetItem(str(base))
                it_b.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                table.setItem(i, 1, it_b)
                rune_str = f"+{rune_bonus}" if rune_bonus >= 0 else str(rune_bonus)
                it_r = QTableWidgetItem(rune_str)
                it_r.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                table.setItem(i, runes_col, it_r)
                if has_totem and totem_col >= 0:
                    totem_str = f"+{totem}" if totem > 0 else str(totem) if totem else ""
                    it_tt = QTableWidgetItem(totem_str)
                    it_tt.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    table.setItem(i, totem_col, it_tt)
                if has_leader and leader_col >= 0:
                    lead_str = f"+{lead}" if lead > 0 else str(lead) if lead else ""
                    it_l = QTableWidgetItem(lead_str)
                    it_l.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    table.setItem(i, leader_col, it_l)
                it_t = QTableWidgetItem(str(total))
                it_t.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                table.setItem(i, total_col, it_t)
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        table.setWordWrap(False)
        table.ensurePolished()
        table.resizeColumnsToContents()
        table.setMinimumWidth(header.length() + dp(4))
        header.setStretchLastSection(True)
        w.setMinimumWidth(max(dp(350), table.minimumWidth() + dp(24)))
        table.resizeRowsToContents()
        table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        table.setFixedHeight(table.verticalHeader().length() + header.sizeHint().height() + dp(4))
        v.addWidget(table)
        return w

    def _build_runes_tab(self, result: GreedyUnitResult) -> QWidget:
        frame, layout = self._section(tr("header.runes"))
        grid = QGridLayout()
        grid.setSpacing(dp(8))
        layout.addLayout(grid)
        self._rune_grid = grid
        for slot in range(1, 7):
            rune_id = (result.runes_by_slot or {}).get(slot)
            rune = self._rune_lookup.get(rune_id) if rune_id else None
            if rune is not None:
                card = self._build_rune_frame(rune, slot)
            else:
                text = tr("result.unavailable_item", id=rune_id) if rune_id else tr("artifact.no_rune")
                card = self._missing_equipment_card(tr("card.rune_slot", slot=slot), text, "runeCard")
            self._rune_cards.append(card)
        return frame

    @staticmethod
    def _missing_equipment_card(title: str, message: str, name: str) -> QFrame:
        card = QFrame()
        card.setObjectName(name)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(dp(10), dp(8), dp(10), dp(8))
        layout.addWidget(QLabel(title))
        note = QLabel(message)
        note.setObjectName("ResultSecondary")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()
        return card

    def _build_artifacts_tab(self, result: GreedyUnitResult) -> QWidget:
        w, v = self._section(tr("ui.artifacts_title"))
        row = QHBoxLayout()
        row.setSpacing(dp(8))
        v.addLayout(row)

        for art_type in (1, 2):
            aid = int((result.artifacts_by_type or {}).get(art_type, 0) or 0)
            kind = _artifact_kind_label(art_type)
            art = self._artifact_lookup.get(aid) if aid else None
            if art is None:
                text = tr("result.unavailable_item", id=aid) if aid else tr("artifact.no_artifact")
                row.addWidget(self._missing_equipment_card(kind, text, "artifactCard"), 1)
                continue

            frame = QFrame()
            frame.setObjectName("artifactCard")
            fv = QVBoxLayout(frame)
            fv.setContentsMargins(dp(12), dp(10), dp(12), dp(10))
            fv.setSpacing(dp(4))

            # Header row: kind + upgrade level
            _ah = QHBoxLayout()
            _ah.setSpacing(dp(6))
            icon = _artifact_type_icon(art_type, _artifact_quality_tier(art), art)
            if not icon.isNull():
                icon_label = QLabel()
                icon_label.setPixmap(icon.pixmap(dp(44), dp(44)))
                _ah.addWidget(icon_label)
            _kind_lbl = QLabel(kind)
            _kind_lbl.setStyleSheet(
                f"font-size: 13pt; font-weight: 600; color: {_theme.C['text_dim']}; border: none;"
            )
            _ah.addWidget(_kind_lbl)
            _upg_lbl = QLabel(f"+{int(art.level or 0)}")
            _upg_lbl.setStyleSheet(
                f"font-size: 12pt; color: {_theme.C['text_dim']}; border: none;"
            )
            _ah.addWidget(_upg_lbl)
            _ah.addStretch()
            fv.addLayout(_ah)
            owner_uid = int(art.occupied_id or 0)
            if owner_uid > 0:
                owner = self._unit_label_fn(owner_uid)
                owner_row = QHBoxLayout()
                owner_icon = self._unit_icon_fn(owner_uid)
                if not owner_icon.isNull():
                    owner_portrait = QLabel()
                    owner_portrait.setPixmap(owner_icon.pixmap(dp(32), dp(32)))
                    owner_row.addWidget(owner_portrait)
                owner_lbl = QLabel(tr("ui.current_on", owner=owner))
                owner_lbl.setStyleSheet(f"color: {_theme.C['text_dim']}; font-size: 11pt;")
                owner_lbl.setTextFormat(Qt.PlainText)
                owner_lbl.setWordWrap(True)
                owner_row.addWidget(owner_lbl, 1)
                fv.addLayout(owner_row)

            if art.pri_effect:
                _eid = int(art.pri_effect[0] or 0)
                _val = art.pri_effect[1] if len(art.pri_effect) > 1 else 0
                _focus = ARTIFACT_MAIN_FOCUS_BY_EFFECT_ID.get(_eid, "")
                _main_text = f"{_focus} +{int(_val)}" if _focus else _artifact_effect_text(_eid, _val)
                _main_lbl = QLabel(_main_text)
                _main_lbl.setStyleSheet(
                    f"font-size: 16pt; font-weight: bold; color: {_theme.C['text']}; "
                    f"border: none; padding: {dp(2)}px 0 {dp(3)}px 0;"
                )
                fv.addWidget(_main_lbl)

            sec_lines: List[str] = []
            for sec in (art.sec_effects or []):
                if not sec:
                    continue
                try:
                    eid = int(sec[0] or 0)
                    val = sec[1] if len(sec) > 1 else 0
                except Exception:
                    continue
                sec_lines.append(f"• {_artifact_effect_text(eid, val)}")
            if sec_lines:
                for line in sec_lines:
                    lbl = QLabel(line)
                    lbl.setStyleSheet(
                        f"font-size: 13pt; color: {_theme.C['text']}; border: none;"
                    )
                    lbl.setWordWrap(True)
                    fv.addWidget(lbl)

            fv.addStretch()
            row.addWidget(frame, 1)

        return w

    def _build_rune_frame(self, rune: Rune, slot: int) -> QWidget:
        frame = QFrame()
        frame.setObjectName("runeCard")
        frame.setMinimumWidth(dp(185))
        main_v = QVBoxLayout(frame)
        main_v.setSpacing(dp(4))
        main_v.setContentsMargins(dp(12), dp(10), dp(12), dp(10))

        owner_uid = self._mode_rune_owner.get(rune.rune_id)
        if not owner_uid and rune.occupied_type == 1 and rune.occupied_id:
            owner_uid = int(rune.occupied_id)

        eff = float(rune_efficiency(rune))
        eff_color = (
            _theme.C["green"] if eff >= 80
            else _theme.C["orange"] if eff >= 60
            else _theme.C["text_dim"]
        )

        # Row 1: Slot label + owner icon + efficiency
        row1 = QHBoxLayout()
        row1.setSpacing(dp(4))
        slot_lbl = QLabel(f"{tr('ui.slot')} {slot}")
        slot_lbl.setStyleSheet(
            f"font-size: 12pt; font-weight: 600; color: {_theme.C['text_dim']}; "
            f"background: transparent; border: none;"
        )
        row1.addWidget(slot_lbl)
        row1.addStretch()
        if owner_uid:
            monster_icon = self._unit_icon_fn(owner_uid)
            if not monster_icon.isNull():
                owner_icon_lbl = QLabel()
                owner_icon_lbl.setPixmap(monster_icon.pixmap(dp(40), dp(40)))
                owner_icon_lbl.setStyleSheet("border: none; background: transparent;")
                row1.addWidget(owner_icon_lbl)
        eff_lbl = QLabel(f"{eff:.1f}%")
        eff_lbl.setStyleSheet(
            f"font-size: 12pt; font-weight: 700; color: {eff_color}; "
            f"background: transparent; border: none;"
        )
        row1.addWidget(eff_lbl)
        main_v.addLayout(row1)

        # Row 2: Set icon + set name + upgrade level
        row2 = QHBoxLayout()
        row2.setSpacing(dp(5))
        set_icon = self._set_icon_fn(rune.set_id)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(dp(40), dp(40))
        icon_lbl.setStyleSheet("border: none; background: transparent;")
        if not set_icon.isNull():
            icon_lbl.setPixmap(set_icon.pixmap(icon_lbl.size()))
        row2.addWidget(icon_lbl)
        set_name = SET_NAMES.get(rune.set_id, f"Set {rune.set_id}")
        set_lbl = QLabel(set_name)
        set_lbl.setStyleSheet(
            f"font-size: 12pt; font-weight: 600; color: {_theme.C['accent']}; border: none;"
        )
        row2.addWidget(set_lbl)
        level = int(rune.upgrade_curr or 0)
        projected = projected_mainstat_value(rune)
        unfinished = 12 <= level < 15
        upg_lbl = QLabel(f"+{level} → +15" if unfinished else f"+{level}")
        upg_lbl.setStyleSheet(
            f"font-size: 12pt; color: {_theme.C['orange' if unfinished else 'text_dim']}; border: none;"
        )
        if unfinished:
            upg_lbl.setToolTip(tr(
                "result.rune_projected", level=level,
                current=self._stat_label(rune.pri_eff), projected=self._stat_label((rune.pri_eff[0], projected)),
            ))
        row2.addWidget(upg_lbl)
        row2.addStretch()
        main_v.addLayout(row2)

        # Owner name (if rune is borrowed from another unit)
        if owner_uid:
            owner = self._unit_label_fn(owner_uid)
            owner_src = QLabel(tr("ui.current_on", owner=owner))
            owner_src.setStyleSheet(
                f"color: {_theme.C['text_dim']}; font-size: 11pt; border: none;"
            )
            owner_src.setTextFormat(Qt.PlainText)
            owner_src.setWordWrap(True)
            main_v.addWidget(owner_src)

        # Main stat
        main_lbl = QLabel(self._stat_label((rune.pri_eff[0], projected)))
        main_lbl.setStyleSheet(
            f"font-size: 16pt; font-weight: bold; color: {_theme.C['text']}; "
            f"border: none; padding: {dp(2)}px 0 {dp(3)}px 0;"
        )
        main_v.addWidget(main_lbl)

        # Prefix
        pfx = self._prefix_text(rune.prefix_eff)
        if pfx != "—":
            pfx_lbl = QLabel(f"{tr('ui.prefix')}: {pfx}")
            pfx_lbl.setStyleSheet(
                f"font-size: 12pt; color: {_theme.C['text_dim']}; border: none;"
            )
            main_v.addWidget(pfx_lbl)

        for sec in (rune.sec_eff or []):
            if not sec:
                continue
            eff_id = int(sec[0] or 0)
            value = int(sec[1] or 0)
            gem_flag = int(sec[2] or 0) if len(sec) >= 3 else 0
            grind = int(sec[3] or 0) if len(sec) >= 4 else 0
            key = EFFECT_ID_TO_MAINSTAT_KEY.get(eff_id, f"Effect {eff_id}")
            total = value + grind
            base_text = self._rune_stat_text(key, total)
            if grind:
                pct = "%" if key in self._PCT_KEYS else ""
                base_text += f" <span style='color: #FFD700;'>({value}+{grind}{pct})</span>"
            if gem_flag:
                base_text = f"<span style='color:#1abc9c'>{base_text} [Gem]</span>"
            lbl = QLabel(base_text)
            lbl.setTextFormat(Qt.RichText)
            lbl.setStyleSheet(
                f"font-size: 13pt; color: {_theme.C['text']}; border: none;"
            )
            main_v.addWidget(lbl)

        frame.setMinimumHeight(main_v.sizeHint().height())
        return frame

    _PCT_KEYS = {"HP%", "ATK%", "DEF%", "CR", "CD", "RES", "ACC"}

    def _rune_stat_name(self, key: str) -> str:
        base = key.rstrip("%")
        translated = tr("card_stat." + base)
        return translated if not translated.startswith("card_stat.") else base

    def _rune_stat_text(self, key: str, value: int) -> str:
        name = self._rune_stat_name(key)
        suffix = "%" if key in self._PCT_KEYS else ""
        return f"{name} +{value}{suffix}"

    def _stat_label(self, stat: Tuple[int, int]) -> str:
        eff_id, value = stat
        key = EFFECT_ID_TO_MAINSTAT_KEY.get(int(eff_id or 0), f"Effect {eff_id}")
        return self._rune_stat_text(key, int(value))

    def _prefix_text(self, prefix: Tuple[int, int]) -> str:
        if not prefix or prefix[0] == 0:
            return "—"
        return self._stat_label(prefix)

    def _fmt(self, value: Any) -> str:
        if isinstance(value, float):
            return f"{value:.2f}"
        return str(value)

    def _on_save(self):
        self.saved = True
        self.btn_save.setEnabled(False)
        self.btn_save.setText(tr("btn.saved"))

    def _compare_enabled(self) -> bool:
        if not self._has_baseline_compare:
            return False
        if self._compare_checkbox is None:
            return False
        return bool(self._compare_checkbox.isChecked())

    def _on_compare_toggle(self, _checked: bool) -> None:
        if self._current_key is not None:
            self._render_details(self._current_key)
