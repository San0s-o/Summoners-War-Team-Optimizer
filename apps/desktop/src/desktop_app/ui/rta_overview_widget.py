from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QGridLayout, QPushButton,
)

from desktop_app.domain.models import AccountData, Unit, Rune, Artifact, Relic, compute_unit_stats, team_set_bonus
from desktop_app.domain.monster_db import MonsterDB, leader_bonus
from desktop_app.ui.siege_cards_widget import LeadPicker, MonsterCard, _icon_for, _build_stat_breakdown
from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp


MIN_COLUMNS = 4
MAX_COLUMNS = 6


class RtaOverviewWidget(QWidget):
    """Shows all fully-equipped RTA monsters in a sortable RTA grid by SPD.

    The lead at the top can be switched to see how stats and turn order change.
    Grid columns can be adjusted with Ctrl + mouse wheel (4..6).
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._account: Optional[AccountData] = None
        self._monster_db: Optional[MonsterDB] = None
        self._assets_dir: Optional[Path] = None
        self._columns = MIN_COLUMNS

        outer = QVBoxLayout(self)
        outer.setContentsMargins(dp(4), dp(4), dp(4), dp(4))
        outer.setSpacing(dp(4))

        self._lead_picker = LeadPicker()
        self._lead_picker.changed.connect(self._render_grid)
        outer.addWidget(self._lead_picker)

        # ── scrollable card grid ─────────────────────────────
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll.viewport().installEventFilter(self)
        outer.addWidget(self._scroll, 1)

        self._container = QWidget()
        self._grid = QGridLayout(self._container)
        self._grid.setAlignment(Qt.AlignTop)
        self._grid.setSpacing(dp(6))
        self._scroll.setWidget(self._container)

        self._fill_leads()
        self._render_grid()

    def eventFilter(self, watched, event) -> bool:
        if watched is self._scroll.viewport() and event.type() == QEvent.Wheel:
            if bool(event.modifiers() & Qt.ControlModifier):
                delta_y = int(event.angleDelta().y())
                if delta_y > 0:
                    self._set_columns(self._columns + 1)
                elif delta_y < 0:
                    self._set_columns(self._columns - 1)
                event.accept()
                return True
        return super().eventFilter(watched, event)

    # ── public API ───────────────────────────────────────────
    def set_context(self, account: AccountData | None, monster_db: MonsterDB, assets_dir: Path) -> None:
        self._account = account
        self._monster_db = monster_db
        self._assets_dir = assets_dir
        self._fill_leads()
        self._render_grid()

    def retranslate(self) -> None:
        self._fill_leads()
        self._render_grid()

    def _fill_leads(self) -> None:
        ready = bool(self._account and self._monster_db)
        self._lead_picker.setVisible(ready)
        if ready:
            self._lead_picker.fill(self._account.rta_active_unit_ids(), self._account, self._monster_db)

    # ── grid rendering ───────────────────────────────────────
    def _render_grid(self) -> None:
        # Clear old cards
        while self._grid.count():
            item = self._grid.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.deleteLater()

        if not self._account or not self._monster_db or not self._assets_dir:
            self._grid.addWidget(QLabel(tr("card.import_account")), 0, 0)
            return

        active_uids = self._account.rta_active_unit_ids()

        # Build (unit, name, element, icon, runes, artifacts, stats) tuples
        entries: List[Tuple[Unit, str, str, QIcon, List[Rune], List[Artifact], Dict[str, Dict[str, int]], int, Optional[Relic]]] = []
        for uid in active_uids:
            unit = self._account.units_by_id.get(uid)
            if not unit:
                continue
            name = self._monster_db.name_for(unit.unit_master_id)
            element = self._monster_db.element_for(unit.unit_master_id)
            icon = _icon_for(self._monster_db, unit.unit_master_id, self._assets_dir)
            runes = self._account.equipped_runes_for(uid, mode="rta")
            artifacts = self._equipped_artifacts_for(uid)
            # buildings (SPD totem) don't apply in RTA
            stats = compute_unit_stats(unit, runes, relic_pct=self._account.relic_stat_pct(uid))
            breakdown = _build_stat_breakdown(unit, artifacts, stats, Counter(leader_bonus(self._lead_picker.lead(), unit, element))
                                              + Counter(team_set_bonus(unit, [[r.set_id for r in runes]])))
            entries.append((unit, name, element, icon, runes, artifacts, breakdown, breakdown["SPD"]["battle"], self._account.unit_relics.get(uid)))

        # Sort by SPD descending (turn order: fastest first)
        entries.sort(key=lambda e: int(e[7]), reverse=True)
        if not entries:
            self._grid.addWidget(QLabel(tr("card.no_rta_team")), 0, 0)

        # Place into adjustable grid
        for col in range(MAX_COLUMNS):
            self._grid.setColumnStretch(col, 1 if col < self._columns else 0)
        for idx, (unit, name, element, icon, runes, artifacts, stats, _spd, relic) in enumerate(entries):
            row, col = divmod(idx, int(self._columns))
            card = MonsterCard(
                unit,
                name,
                element,
                icon,
                runes,
                stats,
                self._assets_dir,
                equipped_artifacts=artifacts,
                relic=relic,
                allow_wide_layout=False,
            )
            # Keep the compact width available when the window is narrow.
            card.setMinimumWidth(min(dp(420), card.minimumSizeHint().width()))
            self._grid.addWidget(card, row, col)

    def _set_columns(self, columns: int) -> None:
        new_columns = max(MIN_COLUMNS, min(MAX_COLUMNS, int(columns)))
        if new_columns == int(self._columns):
            return
        self._columns = int(new_columns)
        self._render_grid()

    def _equipped_artifacts_for(self, unit_id: int) -> List[Artifact]:
        if not self._account:
            return []
        arts = self._account.equipped_artifacts_for(int(unit_id), "rta", fill_missing_from_pve=False)
        return [arts[t] for t in (1, 2) if t in arts]
