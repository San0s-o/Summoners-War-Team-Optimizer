from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QScrollArea, QVBoxLayout

from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp
from desktop_app.ui import theme as _th
from desktop_app.ui.widgets.selection_combos import _UnitSearchComboBox
from desktop_app.ui.main_window_sections.off_optimizer_actions import refresh_opening_turns


def apply_tab_style(window) -> None:
    c = _th.C
    window.centralWidget().setStyleSheet(f"""
        QWidget#workspace {{ background: {c["bg"]}; }}
        QWidget#workspaceRail {{ background: {c["bg_mid"]}; }}
        QLabel#workspaceBrand {{ font-weight: 700; }}
        QLabel#workspaceTitle {{ font-size: {dp(24)}px; font-weight: 700; }}
        QLabel#workspaceStatus {{ color: {c["text_dim"]}; }}
        QTabWidget#workspacePages::pane {{ border: none; }}
        QListWidget#workspaceNavigation {{
            border: none;
            background: {c["bg_mid"]};
        }}
        QListWidget#workspaceNavigation::item {{
            color: {c["text_dim"]};
            padding: {dp(9)}px {dp(8)}px;
            margin-bottom: {dp(3)}px;
            border-left: {dp(3)}px solid transparent;
        }}
        QListWidget#workspaceNavigation::item:hover {{
            color: {c["text"]};
            background: {c["bg"]};
        }}
        QListWidget#workspaceNavigation::item:selected {{
            color: {c["text"]};
            background: {c["bg"]};
            border-left-color: {c["accent"]};
        }}
    """)


def tab_stylesheet() -> str:
    """Shared look of the main tabs and every inner (sub)tab bar."""
    c = _th.C
    is_cp = _th.current_name == "cyberpunk"
    pane_bg = c["tab_pane"]
    tab_text = c["tab_text"]
    tab_sel_text = c["tab_active_text"]
    tab_accent = c["tab_accent"]
    tab_border = c["tab_border"]
    hover_bg = c["tab_hover_accent"] if is_cp else c["bg_mid"]
    hover_text = c["tab_hover_text"]
    extra_tab = "text-transform: uppercase; letter-spacing: 1px; font-weight: 500;" if is_cp else "font-weight: 500;"
    extra_sel = "font-weight: bold;" if is_cp else "font-weight: 600;"
    return (
        f"""
        QTabWidget {{ border: none; background: transparent; }}
        QTabWidget::pane {{
            border: none;
            background: {pane_bg};
            top: {dp(4)}px;
        }}
        QTabBar {{
            qproperty-drawBase: 0;
            background: transparent;
        }}
        QTabBar::tear {{
            width: 0px;
            height: 0px;
        }}
        QTabBar::tab {{
            background: transparent;
            color: {tab_text};
            border: 1px solid transparent;
            border-bottom: 2px solid transparent;
            border-radius: {dp(4)}px;
            padding: {dp(6)}px {dp(14)}px;
            margin-right: {dp(5)}px;
            {extra_tab}
        }}
        QTabBar::tab:selected {{
            background: {hover_bg};
            color: {tab_sel_text};
            border-color: {tab_border};
            border-bottom: 2px solid {tab_accent};
            {extra_sel}
        }}
        QTabBar::tab:hover:!selected {{
            background: {hover_bg};
            color: {hover_text};
            border-color: {tab_border};
        }}
        """
    )


def show_help_dialog(window) -> None:
    dlg = QDialog(window)
    dlg.setWindowTitle(tr("help.title"))
    dlg.resize(dp(720), dp(660))
    layout = QVBoxLayout(dlg)
    layout.setContentsMargins(dp(14), dp(14), dp(14), dp(14))
    layout.setSpacing(dp(10))

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setStyleSheet("QScrollArea { border: none; }")
    layout.addWidget(scroll)

    content = QLabel()
    content.setTextFormat(Qt.RichText)
    content.setWordWrap(True)
    content.setAlignment(Qt.AlignLeft | Qt.AlignTop)
    content.setContentsMargins(dp(14), dp(10), dp(20), dp(14))
    content.setStyleSheet("font-size: 11pt;")
    content.setText(tr("help.content"))
    scroll.setWidget(content)

    btn_close = QPushButton(tr("btn.close"))
    btn_close.clicked.connect(dlg.accept)
    layout.addWidget(btn_close, 0, Qt.AlignRight)
    dlg.exec()


def on_language_changed(window, index: int) -> None:
    pass


def retranslate_ui(window) -> None:
    window.setWindowTitle(tr("main.title"))
    if hasattr(window, "btn_help"):
        window.btn_help.setText(tr("help.title"))
    window.btn_import.setText(tr("main.import_btn"))
    window._set_workspace_account_source(window._workspace_account_source)

    def _set_tab_text(tab_attr: str, key: str) -> None:
        tab = getattr(window, tab_attr, None)
        if tab is None:
            return
        idx = window.tabs.indexOf(tab)
        if idx >= 0:
            window.tabs.setTabText(idx, tr(key))

    def _set_inner_tab_text(inner_tabs_attr: str, tab_index: int, key: str) -> None:
        inner = getattr(window, inner_tabs_attr, None)
        if inner is not None:
            inner.setTabText(tab_index, tr(key))

    # Äußere Gruppen-Tabs
    _set_tab_text("tab_overview", "tab.overview")
    _set_tab_text("tab_monster_collection", "tab.monster_collection")
    _set_tab_text("tab_siege", "tab.siege_group")
    _set_tab_text("tab_wgb", "tab.wgb_group")
    _set_tab_text("tab_rta", "tab.rta_group")
    _set_tab_text("tab_rune_optimization", "tab.rune_optimization")
    _set_tab_text("tab_off_optimizer", "tab.off_optimizer")
    off_strategy = getattr(window, "combo_off_optimizer_strategy", None)
    if off_strategy is not None:
        for data, key in (("first_turn", "off.strategy_first_turn"), ("boosted_damage", "off.strategy_boosted"), ("second_turn", "off.strategy_second_turn")):
            off_strategy.setItemText(off_strategy.findData(data), tr(key))
    _set_tab_text("tab_settings", "tab.settings")
    window.navigation.refresh()
    window._refresh_workspace_title()
    refresh_opening_turns(window)

    # Siege-Gruppe: Aktuell | Builder | Gespeichert
    _set_inner_tab_text("siege_inner_tabs", 0, "tab.subtab_current")
    _set_inner_tab_text("siege_inner_tabs", 1, "tab.subtab_builder")
    _set_inner_tab_text("siege_inner_tabs", 2, "tab.subtab_saved")

    # WGB-Gruppe: Builder | Gespeichert
    _set_inner_tab_text("wgb_inner_tabs", 0, "tab.subtab_builder")
    _set_inner_tab_text("wgb_inner_tabs", 1, "tab.subtab_saved")

    # RTA-Gruppe: Aktuell | Builder | Gespeichert
    _set_inner_tab_text("rta_inner_tabs", 0, "tab.subtab_current")
    _set_inner_tab_text("rta_inner_tabs", 1, "tab.subtab_builder")
    _set_inner_tab_text("rta_inner_tabs", 2, "tab.subtab_saved")
    _set_inner_tab_text("off_optimizer_inner_tabs", 0, "tab.subtab_builder")
    _set_inner_tab_text("off_optimizer_inner_tabs", 1, "tab.subtab_saved")

    window.lbl_saved_siege.setText(tr("label.saved_opt"))
    window.lbl_saved_wgb.setText(tr("label.saved_opt"))
    window.lbl_saved_rta.setText(tr("label.saved_opt"))
    window.btn_delete_saved_siege.setText(tr("btn.delete"))
    window.btn_delete_saved_wgb.setText(tr("btn.delete"))
    window.btn_delete_saved_rta.setText(tr("btn.delete"))

    window.box_siege_select.setTitle(tr("group.siege_select"))
    window.box_siege_select.setToolTip(tr("tooltip.team_slot_leader"))
    for idx, lbl in enumerate(window.lbl_siege_defense, start=1):
        lbl.setText(tr("label.defense", n=idx))
    if hasattr(window, "lbl_siege_leader_hint"):
        window.lbl_siege_leader_hint.setText(tr("label.team_leader_hint"))
        window.lbl_siege_leader_hint.setToolTip(tr("tooltip.team_slot_leader"))
    if hasattr(window, "lbl_siege_slot_headers"):
        keys = ("label.team_slot_1_leader", "label.team_slot_2", "label.team_slot_3")
        for i, lbl in enumerate(window.lbl_siege_slot_headers):
            if i < len(keys):
                lbl.setText(tr(keys[i]))
            if i == 0:
                lbl.setToolTip(tr("tooltip.team_slot_leader"))
    for row in getattr(window, "siege_team_combos", []):
        if row:
            row[0].setToolTip(tr("tooltip.team_slot_leader"))
    window.btn_take_current_siege.setText(tr("btn.take_siege"))
    window.btn_validate_siege.setText(tr("btn.validate_pools"))
    window.btn_edit_presets_siege.setText(tr("btn.builds"))
    window.btn_optimize_siege.setText(tr("btn.optimize"))
    window.lbl_siege_passes.setText(tr("label.passes"))
    window.lbl_siege_workers.setText(tr("label.workers"))
    window.lbl_siege_profile.setText(tr("label.mode"))
    window.spin_multi_pass_siege.setToolTip(tr("tooltip.passes"))
    window.combo_workers_siege.setToolTip(tr("tooltip.workers"))

    window.box_wgb_select.setTitle(tr("group.wgb_select"))
    window.box_wgb_select.setToolTip(tr("tooltip.team_slot_leader"))
    for idx, lbl in enumerate(window.lbl_wgb_defense, start=1):
        lbl.setText(tr("label.defense", n=idx))
    if hasattr(window, "lbl_wgb_leader_hint"):
        window.lbl_wgb_leader_hint.setText(tr("label.team_leader_hint"))
        window.lbl_wgb_leader_hint.setToolTip(tr("tooltip.team_slot_leader"))
    if hasattr(window, "lbl_wgb_slot_headers"):
        keys = ("label.team_slot_1_leader", "label.team_slot_2", "label.team_slot_3")
        for i, lbl in enumerate(window.lbl_wgb_slot_headers):
            if i < len(keys):
                lbl.setText(tr(keys[i]))
            if i == 0:
                lbl.setToolTip(tr("tooltip.team_slot_leader"))
    for row in getattr(window, "wgb_team_combos", []):
        if row:
            row[0].setToolTip(tr("tooltip.team_slot_leader"))
    window.btn_validate_wgb.setText(tr("btn.validate_pools"))
    window.btn_edit_presets_wgb.setText(tr("btn.builds"))
    window.btn_optimize_wgb.setText(tr("btn.optimize"))
    window.lbl_wgb_passes.setText(tr("label.passes"))
    window.lbl_wgb_workers.setText(tr("label.workers"))
    window.lbl_wgb_profile.setText(tr("label.mode"))
    window.spin_multi_pass_wgb.setToolTip(tr("tooltip.passes"))
    window.combo_workers_wgb.setToolTip(tr("tooltip.workers"))

    window.box_rta_select.setTitle(tr("group.rta_select"))
    window.btn_rta_add.setText(tr("btn.add"))
    window.btn_rta_remove.setText(tr("btn.remove"))
    window.btn_take_current_rta.setText(tr("btn.take_rta"))
    window.btn_validate_rta.setText(tr("btn.validate"))
    window.btn_edit_presets_rta.setText(tr("btn.builds"))
    window.btn_edit_presets_off_optimizer.setText(tr("btn.builds"))
    window.btn_optimize_rta.setText(tr("btn.optimize"))
    window.lbl_rta_passes.setText(tr("label.passes"))
    window.lbl_rta_workers.setText(tr("label.workers"))
    window.lbl_rta_profile.setText(tr("label.mode"))
    window.spin_multi_pass_rta.setToolTip(tr("tooltip.passes"))
    window.combo_workers_rta.setToolTip(tr("tooltip.workers"))

    window.lbl_team.setText(tr("label.team"))
    window.btn_new_team.setText(tr("btn.new_team"))
    window.btn_edit_team.setText(tr("btn.edit_team"))
    window.btn_remove_team.setText(tr("btn.delete_team"))
    window.btn_optimize_team.setText(tr("btn.optimize_team"))
    window.lbl_team_passes.setText(tr("label.passes"))
    window.lbl_team_workers.setText(tr("label.workers"))
    window.lbl_team_profile.setText(tr("label.mode"))
    window.spin_multi_pass_team.setToolTip(tr("tooltip.passes"))
    window.combo_workers_team.setToolTip(tr("tooltip.workers"))
    window._refresh_team_combo()

    for cmb in window.findChildren(_UnitSearchComboBox):
        le = cmb.lineEdit()
        if le is not None:
            le.setPlaceholderText(tr("main.search_placeholder"))

    # Retranslate inner subtab labels for Runen & Artefakte
    if hasattr(window, "rune_art_inner_tabs"):
        window.rune_art_inner_tabs.setTabText(0, tr("rune_opt.subtab_runes"))
        window.rune_art_inner_tabs.setTabText(1, tr("rune_opt.subtab_artifacts"))
        window.rune_art_inner_tabs.setTabText(2, tr("rune_opt.subtab_relics"))

    window.overview_widget.retranslate()
    if hasattr(window, "monster_collection_widget"):
        window.monster_collection_widget.retranslate()
    window.rta_overview.retranslate()
    window.rune_optimization_widget.retranslate()
    window.artifact_optimization_widget.retranslate()
    if hasattr(window, "relic_overview_widget"):
        window.relic_overview_widget.retranslate()
    if window.account:
        window._render_siege_raw()
        window._refresh_rune_optimization()
        window._render_wgb_preview()
        window._on_saved_opt_changed("siege")
        window._on_saved_opt_changed("wgb")
        window._on_saved_opt_changed("rta")
        window._on_saved_opt_changed("off_optimizer")

    from desktop_app.ui.main_window_sections.settings_section import retranslate_settings
    retranslate_settings(window)
