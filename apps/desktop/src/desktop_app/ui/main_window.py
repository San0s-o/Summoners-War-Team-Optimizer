from __future__ import annotations

import sys
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Optional, List, Tuple, Dict, Callable, Any

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QStandardItemModel
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel,
    QTabWidget, QComboBox, QFrame, QScrollArea, QSizePolicy
)

from desktop_app.domain.models import AccountData
from desktop_app.domain.monster_db import MonsterDB
from desktop_app.domain.presets import (
    BuildStore,
)
from desktop_app.engine.greedy_optimizer import GreedyUnitResult
from desktop_app.services.account_persistence import AccountPersistence, user_data_dir
from desktop_app.domain.team_store import TeamStore, Team
from desktop_app.domain.optimization_store import OptimizationStore
from desktop_app.ui.main_window_sections.builders_and_saved import (
    init_saved_siege_tab as _sec_init_saved_siege_tab,
    init_saved_wgb_tab as _sec_init_saved_wgb_tab,
    init_saved_rta_tab as _sec_init_saved_rta_tab,
    init_saved_off_optimizer_tab as _sec_init_saved_off_optimizer_tab,
    saved_opt_widgets as _sec_saved_opt_widgets,
    refresh_saved_opt_combo as _sec_refresh_saved_opt_combo,
    on_saved_opt_changed as _sec_on_saved_opt_changed,
    on_delete_saved_opt as _sec_on_delete_saved_opt,
    init_siege_builder_ui as _sec_init_siege_builder_ui,
    init_wgb_builder_ui as _sec_init_wgb_builder_ui,
    init_rta_builder_ui as _sec_init_rta_builder_ui,
    init_off_optimizer_builder_ui as _sec_init_off_optimizer_builder_ui,
)
from desktop_app.ui.main_window_sections.mode_actions import (
    on_take_current_siege as _sec_on_take_current_siege,
    collect_siege_selections as _sec_collect_siege_selections,
    collect_siege_excluded_unit_ids as _sec_collect_siege_excluded_unit_ids,
    validate_team_structure as _sec_validate_team_structure,
    on_validate_siege as _sec_on_validate_siege,
    on_edit_presets_siege as _sec_on_edit_presets_siege,
    on_optimize_siege as _sec_on_optimize_siege,
    units_by_turn_order as _sec_units_by_turn_order,
    units_by_turn_order_grouped as _sec_units_by_turn_order_grouped,
    leader_spd_bonus_map as _sec_leader_spd_bonus_map,
    collect_wgb_selections as _sec_collect_wgb_selections,
    validate_unique_monsters as _sec_validate_unique_monsters,
    on_validate_wgb as _sec_on_validate_wgb,
    on_edit_presets_wgb as _sec_on_edit_presets_wgb,
    on_optimize_wgb as _sec_on_optimize_wgb,
    render_wgb_preview as _sec_render_wgb_preview,
    on_rta_add_monster as _sec_on_rta_add_monster,
    on_rta_remove_monster as _sec_on_rta_remove_monster,
    on_take_current_rta as _sec_on_take_current_rta,
    collect_rta_unit_ids as _sec_collect_rta_unit_ids,
    on_validate_rta as _sec_on_validate_rta,
    on_edit_presets_rta as _sec_on_edit_presets_rta,
    on_optimize_rta as _sec_on_optimize_rta,
)
from desktop_app.ui.main_window_sections.team_section import (
    init_team_tab_ui as _sec_init_team_tab_ui,
    current_team as _sec_current_team,
    refresh_team_combo as _sec_refresh_team_combo,
    select_team_by_id as _sec_select_team_by_id,
    set_team_controls_enabled as _sec_set_team_controls_enabled,
    on_team_selected as _sec_on_team_selected,
    team_units_text as _sec_team_units_text,
    on_new_team as _sec_on_new_team,
    on_edit_team as _sec_on_edit_team,
    on_remove_team as _sec_on_remove_team,
    optimize_team as _sec_optimize_team,
    ensure_siege_team_defaults as _sec_ensure_siege_team_defaults,
)
from desktop_app.ui.main_window_sections.stats_helpers import (
    unit_base_stats as _sec_unit_base_stats,
    unit_leader_bonus as _sec_unit_leader_bonus,
    unit_totem_bonus as _sec_unit_totem_bonus,
    unit_final_spd_value as _sec_unit_final_spd_value,
    unit_final_stats_values as _sec_unit_final_stats_values,
    team_leader_skill as _sec_team_leader_skill,
    spd_from_stat_tuple as _sec_spd_from_stat_tuple,
    spd_from_substats as _sec_spd_from_substats,
)
from desktop_app.ui.main_window_sections.account_units_section import (
    on_import as _sec_on_import,
    apply_saved_account as _sec_apply_saved_account,
    try_restore_snapshot as _sec_try_restore_snapshot,
    icon_for_master_id as _sec_icon_for_master_id,
    rune_set_icon as _sec_rune_set_icon,
    unit_text as _sec_unit_text,
    unit_text_cached as _sec_unit_text_cached,
    populate_combo_with_units as _sec_populate_combo_with_units,
    build_unit_combo_model as _sec_build_unit_combo_model,
    ensure_unit_combo_model as _sec_ensure_unit_combo_model,
    populate_all_dropdowns as _sec_populate_all_dropdowns,
    tab_needs_unit_dropdowns as _sec_tab_needs_unit_dropdowns,
    on_tab_changed as _sec_on_tab_changed,
    ensure_unit_dropdowns_populated as _sec_ensure_unit_dropdowns_populated,
)
from desktop_app.ui.main_window_sections.presentation_section import (
    apply_tab_style as _sec_apply_tab_style,
    show_help_dialog as _sec_show_help_dialog,
    retranslate_ui as _sec_retranslate_ui,
)
from desktop_app.ui.main_window_sections.settings_section import (
    init_settings_ui as _sec_init_settings_ui,
    refresh_settings_import_status as _sec_refresh_settings_import_status,
    refresh_settings_license_status as _sec_refresh_settings_license_status,
    ui_show_extra_info_enabled as _sec_ui_show_extra_info_enabled,
    broken_slot_excluded_set_ids as _sec_broken_slot_excluded_set_ids,
    on_settings_import_json as _sec_on_settings_import_json,
    on_settings_clear_snapshot as _sec_on_settings_clear_snapshot,
    on_settings_activate_license as _sec_on_settings_activate_license,
    on_settings_release_mobile_device as _sec_on_settings_release_mobile_device,
    on_settings_delete_cloud_data as _sec_on_settings_delete_cloud_data,
    on_settings_reset_presets as _sec_on_settings_reset_presets,
    on_settings_clear_optimizations as _sec_on_settings_clear_optimizations,
    on_settings_clear_teams as _sec_on_settings_clear_teams,
    on_settings_check_update as _sec_on_settings_check_update,
    on_settings_extra_info_toggled as _sec_on_settings_extra_info_toggled,
    on_settings_language_changed as _sec_on_settings_language_changed,
)
from desktop_app.ui.main_window_sections.worker_controls_section import (
    max_solver_workers as _sec_max_solver_workers,
    default_solver_workers as _sec_default_solver_workers,
    populate_worker_combo as _sec_populate_worker_combo,
    effective_workers as _sec_effective_workers,
    sync_worker_controls as _sec_sync_worker_controls,
)
from desktop_app.ui.main_window_sections.tab_order_section import (
    on_tab_moved as _sec_on_tab_moved,
    save_tab_order as _sec_save_tab_order,
    restore_tab_order as _sec_restore_tab_order,
)
from desktop_app.ui.main_window_sections.async_progress_section import (
    build_pass_progress_callback as _sec_build_pass_progress_callback,
    run_with_busy_progress as _sec_run_with_busy_progress,
)
from desktop_app.ui.main_window_sections.results_section import (
    show_optimize_results as _sec_show_optimize_results,
)
from desktop_app.ui.main_window_sections.runtime_section import (
    apply_dark_palette as _sec_apply_dark_palette,
    acquire_single_instance as _sec_acquire_single_instance,
    run_app as _sec_run_app,
)
from desktop_app.ui.widgets.workspace_navigation import WorkspaceNavigation
from desktop_app.ui.app_identity import resolve_app_icon
from desktop_app.ui.account_import import AccountImport
from desktop_app.ui.rune_stats_sync import RuneStatsSync
from desktop_app.ui.siege_cards_widget import SiegeDefCardsWidget
from desktop_app.ui.overview_widget import OverviewWidget
from desktop_app.ui.monster_collection_widget import MonsterCollectionWidget
from desktop_app.ui.rta_overview_widget import RtaOverviewWidget
from desktop_app.ui.rune_optimization_widget import RuneOptimizationWidget
from desktop_app.ui.artifact_optimization_widget import ArtifactOptimizationWidget
from desktop_app.ui.relic_overview_widget import RelicOverviewWidget
from desktop_app.ui.farming_priority_widget import FarmingPriorityWidget
from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp
from desktop_app.ui.theme import C
from desktop_app.ui.widgets.chips import import_icon


@dataclass
class TeamSelection:
    team_index: int
    unit_ids: List[int]


class MainWindow(QMainWindow):
    @staticmethod
    def _max_solver_workers() -> int:
        return _sec_max_solver_workers()

    @staticmethod
    def _default_solver_workers() -> int:
        return _sec_default_solver_workers()

    def _populate_worker_combo(self, combo: QComboBox) -> None:
        return _sec_populate_worker_combo(self, combo)

    def _effective_workers(self, quality_profile: str, combo: QComboBox) -> int:
        return _sec_effective_workers(self, quality_profile, combo)

    def _sync_worker_controls(self) -> None:
        return _sec_sync_worker_controls(self)

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("main.title"))
        screen = QApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            self.setMinimumSize(
                min(1200, int(avail.width() * 0.75)),
                min(750, int(avail.height() * 0.80)),
            )
        else:
            self.setMinimumSize(1200, 750)

        self.account: Optional[AccountData] = None
        self._icon_cache: Dict[int, QIcon] = {}
        self._unit_combo_models: Dict[str, QStandardItemModel] = {}  # per rune mode
        self._unit_combo_index_by_uid: Dict[int, int] = {}
        self._unit_text_cache_by_uid: Dict[int, str] = {}
        self._siege_optimization_running = False
        self._lazy_view_dirty: Dict[str, bool] = {}
        self._populated_unit_combo_ids: set[int] = set()
        self._unit_combos_by_tab: Dict[str, List[QComboBox]] = {}
        self._unit_combo_registration_tab = ""
        self._loaded_current_runes_compare_by_mode: Dict[str, Dict[str, Dict[int, Dict[int, int]]]] = {}
        self._off_optimizer_state_restore_pending = False

        # paths
        self.project_root = Path(__file__).resolve().parents[1]
        self.assets_dir = self.project_root / "assets"
        self.config_dir = user_data_dir() if getattr(sys, "frozen", False) else self.project_root / "config"
        self.presets_path = self.config_dir / "build_presets.json"

        # Monster DB (offline)
        self.monster_db = MonsterDB(
            self.assets_dir / "monsters.json",
            self.assets_dir / "monster_meta.json",
            catalog_dir=user_data_dir() / "monster-catalog",
        )
        self.monster_db.load()

        # Presets/Builds
        self.presets = BuildStore.load(self.presets_path)
        self.account_persistence = AccountPersistence()
        self.team_config_path = self.config_dir / "team_presets.json"
        self.team_store = TeamStore.load(self.team_config_path)

        self.opt_store_path = self.config_dir / "saved_optimizations.json"
        self.opt_store = OptimizationStore.load(self.opt_store_path)

        self._init_workspace()

        # Overview
        self.tab_overview = QWidget()
        self.tabs.addTab(self.tab_overview, tr("tab.overview"))
        ov = QVBoxLayout(self.tab_overview)
        ov.setContentsMargins(0, 0, 0, 0)
        self.overview_widget = OverviewWidget()
        ov.addWidget(self.overview_widget)

        # Monster Collection
        self.tab_monster_collection = QWidget()
        self.tabs.addTab(self.tab_monster_collection, tr("tab.monster_collection"))
        mv = QVBoxLayout(self.tab_monster_collection)
        mv.setContentsMargins(0, 0, 0, 0)
        self.monster_collection_widget = MonsterCollectionWidget()
        self.monster_collection_widget.set_context(None, self.monster_db, self.assets_dir)
        mv.addWidget(self.monster_collection_widget)

        # ── Siege-Gruppe ─────────────────────────────────────────
        self.tab_siege = QWidget()
        self.tabs.addTab(self.tab_siege, tr("tab.siege_group"))
        self.siege_inner_tabs = self._create_inner_tabs(self.tab_siege)

        self.tab_siege_raw = QWidget()
        self.siege_inner_tabs.addTab(self.tab_siege_raw, tr("tab.subtab_current"))
        sv = QVBoxLayout(self.tab_siege_raw)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(0)
        self.siege_cards = SiegeDefCardsWidget()
        self.siege_cards.show_empty(tr("card.import_account"))
        sv.addWidget(self.siege_cards)

        self.tab_siege_builder = self._add_scrollable_page(self.siege_inner_tabs, "tab.subtab_builder")
        self._init_siege_builder_ui()

        self.tab_saved_siege = QWidget()
        self.siege_inner_tabs.addTab(self.tab_saved_siege, tr("tab.subtab_saved"))
        self._init_saved_siege_tab()

        # ── WGB-Gruppe ────────────────────────────────────────────
        self.tab_wgb = QWidget()
        self.tabs.addTab(self.tab_wgb, tr("tab.wgb_group"))
        self.wgb_inner_tabs = self._create_inner_tabs(self.tab_wgb)

        self.tab_wgb_builder = self._add_scrollable_page(self.wgb_inner_tabs, "tab.subtab_builder")
        self._init_wgb_builder_ui()

        self.tab_saved_wgb = QWidget()
        self.wgb_inner_tabs.addTab(self.tab_saved_wgb, tr("tab.subtab_saved"))
        self._init_saved_wgb_tab()

        # ── RTA-Gruppe ────────────────────────────────────────────
        self.tab_rta = QWidget()
        self.tabs.addTab(self.tab_rta, tr("tab.rta_group"))
        self.rta_inner_tabs = self._create_inner_tabs(self.tab_rta)

        self.tab_rta_overview = QWidget()
        self.rta_inner_tabs.addTab(self.tab_rta_overview, tr("tab.subtab_current"))
        rv = QVBoxLayout(self.tab_rta_overview)
        self.rta_overview = RtaOverviewWidget()
        rv.addWidget(self.rta_overview)

        self.tab_rta_builder = self._add_scrollable_page(self.rta_inner_tabs, "tab.subtab_builder")
        self._init_rta_builder_ui()

        self.tab_saved_rta = QWidget()
        self.rta_inner_tabs.addTab(self.tab_saved_rta, tr("tab.subtab_saved"))
        self._init_saved_rta_tab()

        # ── Runen & Artefakte (eigene innere Tabs) ────────────────
        self.tab_off_optimizer = QWidget()
        self.tabs.addTab(self.tab_off_optimizer, tr("tab.off_optimizer"))
        self.off_optimizer_inner_tabs = self._create_inner_tabs(self.tab_off_optimizer)

        self.tab_off_optimizer_builder = self._add_scrollable_page(self.off_optimizer_inner_tabs, "tab.subtab_builder")
        self._init_off_optimizer_builder_ui()

        self.tab_saved_off_optimizer = QWidget()
        self.off_optimizer_inner_tabs.addTab(self.tab_saved_off_optimizer, tr("tab.subtab_saved"))
        self._init_saved_off_optimizer_tab()

        self.tab_rune_optimization = QWidget()
        self.tabs.addTab(self.tab_rune_optimization, tr("tab.rune_optimization"))
        self.rune_art_inner_tabs = self._create_inner_tabs(self.tab_rune_optimization)

        self.tab_rune_sub_runes = self._add_scrollable_page(self.rune_art_inner_tabs, "rune_opt.subtab_runes")
        _runes_layout = QVBoxLayout(self.tab_rune_sub_runes)
        _runes_layout.setContentsMargins(0, 0, 0, 0)
        self.rune_optimization_widget = RuneOptimizationWidget(
            rune_set_icon_fn=self._rune_set_icon,
            monster_name_fn=self._monster_name_for_unit_id,
            monster_icon_fn=self._unit_icon_for_unit_id,
        )
        _runes_layout.addWidget(self.rune_optimization_widget)

        self.tab_rune_sub_artifacts = self._add_scrollable_page(self.rune_art_inner_tabs, "rune_opt.subtab_artifacts")
        _artifacts_layout = QVBoxLayout(self.tab_rune_sub_artifacts)
        _artifacts_layout.setContentsMargins(0, 0, 0, 0)
        self.artifact_optimization_widget = ArtifactOptimizationWidget(
            monster_name_fn=self._monster_name_for_unit_id,
            monster_icon_fn=self._unit_icon_for_unit_id,
        )
        _artifacts_layout.addWidget(self.artifact_optimization_widget)

        self.tab_rune_sub_relics = self._add_scrollable_page(self.rune_art_inner_tabs, "rune_opt.subtab_relics")
        _relics_layout = QVBoxLayout(self.tab_rune_sub_relics)
        _relics_layout.setContentsMargins(0, 0, 0, 0)
        self.relic_overview_widget = RelicOverviewWidget(
            monster_name_fn=self._monster_name_for_unit_id,
            monster_icon_fn=self._unit_icon_for_unit_id,
        )
        _relics_layout.addWidget(self.relic_overview_widget)

        self.tab_rune_sub_farming = self._add_scrollable_page(self.rune_art_inner_tabs, "tab.farming_priority")
        _farming_layout = QVBoxLayout(self.tab_rune_sub_farming)
        _farming_layout.setContentsMargins(0, 0, 0, 0)
        self.farming_priority_widget = FarmingPriorityWidget()
        _farming_layout.addWidget(self.farming_priority_widget)

        # Team Manager (fixed + custom teams)
        self.tab_team_builder = QWidget()
        self._init_team_tab_ui()

        # Settings
        self.tab_settings = QWidget()
        self.tabs.addTab(self.tab_settings, tr("tab.settings"))
        self._init_settings_ui()
        self.account_import = AccountImport(self)
        self.rune_stats_sync = RuneStatsSync(self)

        self._unit_dropdowns_populated = False
        self._restore_tab_order()
        self.navigation.refresh()
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.tabs.tabBar().tabMoved.connect(self._on_tab_moved)
        self.tabs.tabBar().tabMoved.connect(self.navigation.refresh)
        for tabs in (
            self.siege_inner_tabs,
            self.wgb_inner_tabs,
            self.rta_inner_tabs,
            self.off_optimizer_inner_tabs,
            self.rune_art_inner_tabs,
        ):
            tabs.currentChanged.connect(lambda _: self._on_tab_changed(self.tabs.currentIndex()))

        self._try_restore_snapshot()

    def _init_workspace(self) -> None:
        root = QWidget()
        root.setObjectName("workspace")
        self.setCentralWidget(root)
        frame = QHBoxLayout(root)
        frame.setContentsMargins(0, 0, 0, 0)
        frame.setSpacing(0)

        rail = QWidget()
        rail.setObjectName("workspaceRail")
        rail.setMinimumWidth(dp(192))
        rail.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        sidebar = QVBoxLayout(rail)
        sidebar.setContentsMargins(dp(12), dp(16), dp(12), dp(12))
        sidebar.setSpacing(dp(14))
        brand = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(resolve_app_icon().pixmap(dp(28), dp(28)))
        brand.addWidget(icon)
        name = QLabel("SW Team Optimizer")
        name.setObjectName("workspaceBrand")
        brand.addWidget(name, 1)
        sidebar.addLayout(brand)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("workspacePages")
        self.tabs.setDocumentMode(True)
        self.navigation = WorkspaceNavigation(self.tabs, rail)
        self.navigation.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        sidebar.addWidget(self.navigation, 1)
        account = QHBoxLayout()
        account.setSpacing(dp(8))
        self.lbl_status = QLabel()
        self.lbl_status.setObjectName("workspaceStatus")
        self.lbl_status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)  # a long file name must not widen the rail
        account.addWidget(self.lbl_status, 1)
        self.btn_import = QPushButton()
        self.btn_import.setProperty("primary", True)
        self.btn_import.setIcon(import_icon(QColor("#ffffff"), dp(20)))
        self.btn_import.setIconSize(QSize(dp(20), dp(20)))
        self.btn_import.setFixedWidth(dp(40))
        self.btn_import.setStyleSheet("padding: 0px;")
        self.btn_import.clicked.connect(self.on_import)
        account.addWidget(self.btn_import)
        sidebar.addLayout(account)
        self._set_workspace_account_source(None)
        self.btn_help = QPushButton(tr("help.title"))
        self.btn_help.clicked.connect(self._show_help_dialog)
        sidebar.addWidget(self.btn_help)
        frame.addWidget(rail)

        content = QWidget()
        body = QVBoxLayout(content)
        body.setContentsMargins(dp(18), dp(14), dp(18), dp(12))
        body.addWidget(self.tabs, 1)
        frame.addWidget(content, 1)
        self._apply_tab_style()

    def _set_workspace_account_source(self, source: str | None) -> None:
        """*source*: name of the import, with its date on a second line."""
        self._workspace_account_source = source
        name, _, date = (source or tr("main.no_import")).partition("\n")
        self.lbl_status.setText(f"<span style='color:{C['text']}'>{escape(name)}</span>" + (f"<br>{date}" if date else ""))
        self.lbl_status.setToolTip(f"<qt>{escape(name)}<br>{date}</qt>")
        self.btn_import.setToolTip(tr("main.import_btn"))
        self.btn_import.setAccessibleName(tr("main.import_btn"))

    def _create_inner_tabs(self, page: QWidget) -> QTabWidget:
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        self._apply_inner_tab_style(tabs)
        layout.addWidget(tabs)
        return tabs

    @staticmethod
    def _add_scrollable_page(tabs: QTabWidget, label: str) -> QWidget:
        page = QWidget()
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        tabs.addTab(scroll, tr(label))
        return page

    def _apply_tab_style(self) -> None:
        return _sec_apply_tab_style(self)

    @staticmethod
    def _apply_inner_tab_style(tab_widget: "QTabWidget") -> None:
        from desktop_app.ui.main_window_sections.presentation_section import tab_stylesheet
        tab_widget.setStyleSheet(tab_stylesheet())

    # ============================================================
    # Tab reordering
    # ============================================================
    _tab_move_guard = False

    def _on_tab_moved(self, from_index: int, to_index: int) -> None:
        return _sec_on_tab_moved(self, from_index, to_index)

    def _save_tab_order(self) -> None:
        return _sec_save_tab_order(self)

    def _restore_tab_order(self) -> None:
        return _sec_restore_tab_order(self)

    # ============================================================
    # Help dialog
    # ============================================================
    def _show_help_dialog(self) -> None:
        return _sec_show_help_dialog(self)

    # ============================================================
    # Import
    # ============================================================
    def on_import(self):
        return _sec_on_import(self)

    def _apply_saved_account(self, account: AccountData, source_label: str) -> None:
        return _sec_apply_saved_account(self, account, source_label)

    def _try_restore_snapshot(self) -> None:
        return _sec_try_restore_snapshot(self)

    def _build_pass_progress_callback(self, label: QLabel, prefix: str) -> Callable[[int, int], None]:
        return _sec_build_pass_progress_callback(self, label, prefix)

    def _run_with_busy_progress(
        self,
        text: str,
        work_fn: Callable[[Callable[[], bool], Callable[[Any], None], Callable[[int, int], None]], Any],
        steps: list | None = None,
    ) -> Any:
        return _sec_run_with_busy_progress(self, text, work_fn, steps=steps)

    # ============================================================
    # Helpers: names+icons
    # ============================================================
    def _icon_for_master_id(self, master_id: int) -> QIcon:
        return _sec_icon_for_master_id(self, master_id)

    def _rune_set_icon(self, set_id: int) -> QIcon:
        return _sec_rune_set_icon(self, set_id)

    def _unit_text(self, unit_id: int) -> str:
        return _sec_unit_text(self, unit_id)

    def _unit_text_cached(self, unit_id: int) -> str:
        return _sec_unit_text_cached(self, unit_id)

    def _populate_combo_with_units(self, cmb: QComboBox):
        return _sec_populate_combo_with_units(self, cmb)

    def _build_unit_combo_model(self, rune_mode: str = "pve") -> QStandardItemModel:
        return _sec_build_unit_combo_model(self, rune_mode)

    def _ensure_unit_combo_model(self, rune_mode: str = "pve") -> QStandardItemModel:
        return _sec_ensure_unit_combo_model(self, rune_mode)

    def _populate_all_dropdowns(self):
        return _sec_populate_all_dropdowns(self)

    def _tab_needs_unit_dropdowns(self, tab: QWidget | None) -> bool:
        return _sec_tab_needs_unit_dropdowns(self, tab)

    def _on_tab_changed(self, index: int) -> None:
        return _sec_on_tab_changed(self, index)

    def _ensure_unit_dropdowns_populated(self, tab: QWidget | None = None) -> None:
        return _sec_ensure_unit_dropdowns_populated(self, tab)

    # ============================================================
    # Saved Optimization Tabs
    # ============================================================
    def _init_saved_siege_tab(self):
        return _sec_init_saved_siege_tab(self)

    def _init_saved_wgb_tab(self):
        return _sec_init_saved_wgb_tab(self)

    def _init_saved_rta_tab(self):
        return _sec_init_saved_rta_tab(self)

    def _init_saved_off_optimizer_tab(self):
        return _sec_init_saved_off_optimizer_tab(self)

    def _saved_opt_widgets(self, mode: str):
        return _sec_saved_opt_widgets(self, mode)

    def _refresh_saved_opt_combo(self, mode: str):
        return _sec_refresh_saved_opt_combo(self, mode)

    def _on_saved_opt_changed(self, mode: str):
        return _sec_on_saved_opt_changed(self, mode)

    def _on_delete_saved_opt(self, mode: str):
        return _sec_on_delete_saved_opt(self, mode)

    # ============================================================
    # Siege raw view
    # ============================================================
    def _render_siege_raw(self):
        if not self.account:
            return
        self.siege_cards.render(self.account, self.monster_db, self.assets_dir)

    def _refresh_rune_optimization(self) -> None:
        self.rune_optimization_widget.set_account(self.account)
        self.artifact_optimization_widget.set_account(self.account)
        self.relic_overview_widget.set_account(self.account)

    def _refresh_rune_artifacts_only(self) -> None:
        self.rune_optimization_widget.set_account(self.account)
        self.artifact_optimization_widget.set_account(self.account)
        self.relic_overview_widget.set_account(self.account)

    # ============================================================
    # Custom Builders UI
    # ============================================================
    def _init_siege_builder_ui(self):
        return _sec_init_siege_builder_ui(self)

    def _init_wgb_builder_ui(self):
        return _sec_init_wgb_builder_ui(self)

    def _init_rta_builder_ui(self):
        return _sec_init_rta_builder_ui(self)

    def _init_off_optimizer_builder_ui(self):
        return _sec_init_off_optimizer_builder_ui(self)

    def _init_team_tab_ui(self):
        return _sec_init_team_tab_ui(self)

    def _current_team(self) -> Team | None:
        return _sec_current_team(self)

    def _refresh_team_combo(self) -> None:
        return _sec_refresh_team_combo(self)

    def _select_team_by_id(self, tid: str) -> None:
        return _sec_select_team_by_id(self, tid)

    def _set_team_controls_enabled(self, has_account: bool) -> None:
        return _sec_set_team_controls_enabled(self, has_account)

    def _on_team_selected(self) -> None:
        return _sec_on_team_selected(self)

    def _team_units_text(self, team: Team) -> str:
        return _sec_team_units_text(self, team)

    def _on_new_team(self) -> None:
        return _sec_on_new_team(self)

    def _on_edit_team(self) -> None:
        return _sec_on_edit_team(self)

    def _on_remove_team(self) -> None:
        return _sec_on_remove_team(self)

    def _optimize_team(self) -> None:
        return _sec_optimize_team(self)

    def _show_optimize_results(
        self,
        title: str,
        summary: str,
        results: List[GreedyUnitResult],
        unit_team_index: Optional[Dict[int, int]] = None,
        unit_display_order: Optional[Dict[int, int]] = None,
        mode: str = "",
        teams: Optional[List[List[int]]] = None,
        team_header_by_index: Optional[Dict[int, str]] = None,
        group_size: int = 3,
    ) -> None:
        return _sec_show_optimize_results(
            self,
            title,
            summary,
            results,
            unit_team_index=unit_team_index,
            unit_display_order=unit_display_order,
            mode=mode,
            teams=teams,
            team_header_by_index=team_header_by_index,
            group_size=group_size,
        )

    def _monster_name_for_unit_id(self, unit_id: int) -> str:
        if not self.account:
            return ""
        unit = self.account.units_by_id.get(int(unit_id or 0))
        if unit is None:
            return ""
        return self.monster_db.name_for(unit.unit_master_id)

    def _unit_icon_for_unit_id(self, unit_id: int) -> QIcon:
        if not self.account:
            return QIcon()
        u = self.account.units_by_id.get(unit_id)
        if not u:
            return QIcon()
        return self._icon_for_master_id(u.unit_master_id)

    def _unit_base_stats(self, unit_id: int) -> Dict[str, int]:
        return _sec_unit_base_stats(self, unit_id)

    def _unit_leader_bonus(self, unit_id: int, team_unit_ids: List[int]) -> Dict[str, int]:
        return _sec_unit_leader_bonus(self, unit_id, team_unit_ids)

    def _unit_totem_bonus(self, unit_id: int) -> Dict[str, int]:
        return _sec_unit_totem_bonus(self, unit_id)

    def _unit_final_spd_value(
        self,
        unit_id: int,
        team_unit_ids: List[int],
        runes_by_unit: Dict[int, Dict[int, int]],
        artifacts_by_unit: Optional[Dict[int, Dict[int, int]]] = None,
    ) -> int:
        return _sec_unit_final_spd_value(self, unit_id, team_unit_ids, runes_by_unit, artifacts_by_unit)

    def _unit_final_stats_values(
        self,
        unit_id: int,
        team_unit_ids: List[int],
        runes_by_unit: Dict[int, Dict[int, int]],
        artifacts_by_unit: Optional[Dict[int, Dict[int, int]]] = None,
    ) -> Dict[str, int]:
        return _sec_unit_final_stats_values(self, unit_id, team_unit_ids, runes_by_unit, artifacts_by_unit)

    def _team_leader_skill(self, team_unit_ids: List[int]):
        return _sec_team_leader_skill(self, team_unit_ids)

    def _spd_from_stat_tuple(self, stat: Tuple[int, int] | Tuple[int, int, int, int]) -> int:
        return _sec_spd_from_stat_tuple(self, stat)

    def _spd_from_substats(self, subs: List[Tuple[int, int, int, int]]) -> int:
        return _sec_spd_from_substats(self, subs)

    def _ensure_siege_team_defaults(self) -> None:
        return _sec_ensure_siege_team_defaults(self)

    # ============================================================
    # Siege actions
    # ============================================================
    def on_take_current_siege(self):
        return _sec_on_take_current_siege(self)

    def _collect_siege_selections(self) -> List[TeamSelection]:
        return _sec_collect_siege_selections(self)

    def _collect_siege_excluded_unit_ids(self) -> List[int]:
        return _sec_collect_siege_excluded_unit_ids(self)

    def _validate_team_structure(self, label: str, selections: List[TeamSelection], must_have_team_size: int) -> Tuple[bool, str, List[int]]:
        return _sec_validate_team_structure(self, label, selections, must_have_team_size)

    def on_validate_siege(self):
        return _sec_on_validate_siege(self)

    def on_edit_presets_siege(self):
        return _sec_on_edit_presets_siege(self)

    def on_optimize_siege(self):
        return _sec_on_optimize_siege(self)

    def _units_by_turn_order(self, mode: str, unit_ids: List[int]) -> List[int]:
        return _sec_units_by_turn_order(self, mode, unit_ids)

    def _units_by_turn_order_grouped(self, mode: str, unit_ids: List[int], group_size: int) -> List[int]:
        return _sec_units_by_turn_order_grouped(self, mode, unit_ids, group_size)

    def _leader_spd_bonus_map(self, teams: List[List[int]]) -> Dict[int, int]:
        return _sec_leader_spd_bonus_map(self, teams)

    # ============================================================
    # WGB Builder
    # ============================================================
    def _collect_wgb_selections(self) -> List[TeamSelection]:
        return _sec_collect_wgb_selections(self)

    def _validate_unique_monsters(self, all_unit_ids: List[int]) -> Tuple[bool, str]:
        return _sec_validate_unique_monsters(self, all_unit_ids)

    def on_validate_wgb(self):
        return _sec_on_validate_wgb(self)

    def on_edit_presets_wgb(self):
        return _sec_on_edit_presets_wgb(self)

    def on_optimize_wgb(self):
        return _sec_on_optimize_wgb(self)

    def _render_wgb_preview(self, selections: List[TeamSelection] | None = None):
        return _sec_render_wgb_preview(self, selections)

    # ============================================================
    # RTA Builder
    # ============================================================
    def _on_rta_add_monster(self):
        return _sec_on_rta_add_monster(self)

    def _on_rta_remove_monster(self):
        return _sec_on_rta_remove_monster(self)

    def on_take_current_rta(self):
        return _sec_on_take_current_rta(self)

    def _collect_rta_unit_ids(self) -> List[int]:
        return _sec_collect_rta_unit_ids(self)

    def on_validate_rta(self):
        return _sec_on_validate_rta(self)

    def on_edit_presets_rta(self):
        return _sec_on_edit_presets_rta(self)

    def on_optimize_rta(self):
        return _sec_on_optimize_rta(self)

    def _retranslate_ui(self) -> None:
        return _sec_retranslate_ui(self)

    # ============================================================
    # Settings tab
    # ============================================================
    def _init_settings_ui(self):
        return _sec_init_settings_ui(self)

    def _refresh_settings_import_status(self):
        return _sec_refresh_settings_import_status(self)

    def _refresh_settings_license_status(self):
        return _sec_refresh_settings_license_status(self)

    def _on_settings_import_json(self):
        return _sec_on_settings_import_json(self)

    def _on_settings_clear_snapshot(self):
        return _sec_on_settings_clear_snapshot(self)

    def _on_settings_activate_license(self):
        return _sec_on_settings_activate_license(self)

    def _on_settings_release_mobile_device(self):
        return _sec_on_settings_release_mobile_device(self)

    def _on_settings_delete_cloud_data(self):
        return _sec_on_settings_delete_cloud_data(self)

    def _on_settings_reset_presets(self):
        return _sec_on_settings_reset_presets(self)

    def _on_settings_clear_optimizations(self):
        return _sec_on_settings_clear_optimizations(self)

    def _on_settings_clear_teams(self):
        return _sec_on_settings_clear_teams(self)

    def _on_settings_check_update(self):
        return _sec_on_settings_check_update(self)

    def _on_settings_extra_info_toggled(self, enabled: bool):
        return _sec_on_settings_extra_info_toggled(self, enabled)

    def _on_settings_language_changed(self, index: int):
        return _sec_on_settings_language_changed(self, index)

    def _show_extra_info_enabled(self) -> bool:
        return bool(_sec_ui_show_extra_info_enabled(self))

    def _broken_slot_excluded_set_ids(self) -> set[int]:
        return set(_sec_broken_slot_excluded_set_ids(self))


def _apply_dark_palette(app: QApplication) -> None:
    return _sec_apply_dark_palette(app)


def _acquire_single_instance():
    return _sec_acquire_single_instance()


def run_app():
    return _sec_run_app(MainWindow)
