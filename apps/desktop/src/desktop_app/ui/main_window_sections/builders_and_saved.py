from __future__ import annotations

from typing import List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
    QPushButton,
    QMessageBox,
)

from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp
from desktop_app.ui import theme as _theme
from desktop_app.ui.siege_cards_widget import SiegeDefCardsWidget, lead_text
from desktop_app.ui.widgets.def_board import ActionBar, DefBoard, ToggleSwitch
from desktop_app.ui.widgets.selection_combos import _UnitSearchComboBox
from desktop_app.ui.widgets.close_button import close_icon
from desktop_app.ui.widgets.rta_order_grid import RtaOrderGrid
from desktop_app.ui.widgets.unit_build_editor_widget import SegmentedChoice
from desktop_app.ui.widgets.unit_slot_card import UnitSlotCard
from desktop_app.ui.main_window_sections.off_optimizer_actions import (
    on_edit_presets as _off_on_edit_presets,
    on_optimize as _off_on_optimize,
)
from desktop_app.services.cloud_learning_service import delete_saved_optimization


def _add_clear_action(cmb: _UnitSearchComboBox) -> None:
    le = cmb.lineEdit()
    if le is not None:
        act = le.addAction(close_icon(), QLineEdit.TrailingPosition)
        act.setToolTip(tr("tooltip.clear_slot"))
        act.triggered.connect(lambda checked=False, c=cmb: c.clear_selection())


# ── shared toolbar styles ────────────────────────────────────
def _settings_frame_style() -> str:
    c = _theme.C
    return (
        f"QFrame#OptSettings {{ background: {c['settings_bg']}; border: 1px solid {c['border']}; border-radius: 10px; }}"
        f"QLabel {{ background: transparent; border: none; color: {c['text_dim']}; font-size: 11pt; }}"
        f"QFrame#OptSettings QComboBox, QFrame#OptSettings QSpinBox {{"
        " background: transparent; border: none; min-height: 24px; padding: 0 6px; }"
        "QFrame#OptSettings QComboBox:focus, QFrame#OptSettings QSpinBox:focus { border: none; outline: none; }"
        f"QFrame#OptSettings QComboBox::drop-down {{ border: none; width: {dp(16)}px; }}"
        "QFrame#OptSettings QSpinBox::up-button, QFrame#OptSettings QSpinBox::down-button { width: 0px; border: none; }"
        f"QFrame#OptSettings QComboBox QAbstractItemView {{"
        f" background: {c['bg_card']}; border: 1px solid {c['border']}; border-radius: 8px; outline: none; padding: 2px; }}"
        "QFrame#OptSettings QComboBox QAbstractItemView::item { margin: 0; border: none; padding: 6px 8px; }"
    )


def _status_lbl_style() -> str:
    return f"color: {_theme.C['text_dim']}; font-size: 11pt; font-weight: 500;"


def _vsep() -> QFrame:
    """Thin vertical separator for toolbars."""
    sep = QFrame()
    sep.setFixedWidth(1)
    sep.setStyleSheet(f"background: {_theme.C['border']}; border: none;")
    return sep


def _make_settings_frame(*widgets_with_labels) -> QFrame:
    """Wrap (label, widget) pairs in a styled settings frame."""
    frame = QFrame()
    frame.setObjectName("OptSettings")
    frame.setStyleSheet(_settings_frame_style())
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(dp(8), dp(3), dp(8), dp(3))
    layout.setSpacing(dp(5))
    for item in widgets_with_labels:
        if isinstance(item, str):
            item = QLabel(item)
        if isinstance(item, QLabel):
            item.setStyleSheet(f"color: {_theme.C['text_dim']}; font-size: 11pt; background: transparent; border: none;")
        layout.addWidget(item)
    return frame


def _init_saved_tab(window, mode: str, page: QWidget) -> None:
    layout = QVBoxLayout(page)
    layout.setContentsMargins(dp(10), dp(10), dp(10), dp(8))
    layout.setSpacing(dp(8))
    toolbar = QFrame()
    toolbar.setObjectName("SavedToolbar")
    toolbar.setStyleSheet(
        f"QFrame#SavedToolbar {{ background: {_theme.C['bg_mid']}; border-radius: {dp(4)}px; }}"
    )
    row = QHBoxLayout(toolbar)
    row.setContentsMargins(dp(10), dp(6), dp(10), dp(6))
    label = QLabel(tr("label.saved_opt"))
    label.setStyleSheet("font-weight: 600;")
    row.addWidget(label)
    combo = QComboBox()
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(18)
    label.setBuddy(combo)
    combo.currentIndexChanged.connect(lambda: window._on_saved_opt_changed(mode))
    row.addWidget(combo, 1)
    delete = QPushButton(tr("btn.delete"))
    delete.setProperty("danger", True)
    delete.clicked.connect(lambda: window._on_delete_saved_opt(mode))
    row.addWidget(delete)
    layout.addWidget(toolbar)
    cards = SiegeDefCardsWidget()
    layout.addWidget(cards, 1)

    setattr(window, f"lbl_saved_{mode}", label)
    setattr(window, f"saved_{mode}_combo", combo)
    setattr(window, f"btn_delete_saved_{mode}", delete)
    setattr(window, f"saved_{mode}_cards", cards)
    window._refresh_saved_opt_combo(mode)


def init_saved_siege_tab(window) -> None:
    _init_saved_tab(window, "siege", window.tab_saved_siege)


def init_saved_wgb_tab(window) -> None:
    _init_saved_tab(window, "wgb", window.tab_saved_wgb)


def init_saved_rta_tab(window) -> None:
    _init_saved_tab(window, "rta", window.tab_saved_rta)


def init_saved_off_optimizer_tab(window) -> None:
    _init_saved_tab(window, "off_optimizer", window.tab_saved_off_optimizer)


# Which equipment the monsters of a builder tab fight with; off-optimizer slots follow the content tile.
_RUNE_MODE_BY_TAB = {"siege": "siege", "wgb": "siege", "rta": "rta"}


def new_unit_search_combo(window, min_width: int = 300) -> _UnitSearchComboBox:
    """Create a standardized monster-search combo used across builder tabs."""
    if not hasattr(window, "_all_unit_combos"):
        window._all_unit_combos = []
    if not hasattr(window, "_unit_combos_by_tab"):
        window._unit_combos_by_tab = {}
    cmb = _UnitSearchComboBox()
    cmb.setMinimumWidth(int(min_width))
    window._all_unit_combos.append(cmb)
    tab_key = str(getattr(window, "_unit_combo_registration_tab", "") or "").strip().lower()
    cmb.rune_mode = _RUNE_MODE_BY_TAB.get(tab_key, "pve")
    if tab_key:
        window._unit_combos_by_tab.setdefault(tab_key, []).append(cmb)
    return cmb


def _guild_lead_text(window, uid: int) -> str:
    unit = window.account.units_by_id.get(int(uid)) if window.account else None
    lead = window.monster_db.leader_skill_for(unit.unit_master_id) if unit else None
    if lead is None or lead.area not in ("General", "Guild"):
        return ""
    return lead_text(lead)


def _master_id(window, uid: int) -> int:
    unit = window.account.units_by_id.get(int(uid)) if window.account else None
    return int(unit.unit_master_id) if unit else 0


def refresh_def_summary(window, mode: str) -> None:
    """Action bar: how many defs are about to be optimized."""
    teams = [card.unit_ids() for card in getattr(window, f"{mode}_board").cards if card.is_active()]
    count, monsters = sum(1 for ids in teams if ids), sum(map(len, teams))
    getattr(window, f"lbl_{mode}_summary").setText(
        tr("builder.selected_one", m=monsters) if count == 1 else tr("builder.selected", n=count, m=monsters))
    getattr(window, f"btn_optimize_{mode}").setText(
        tr("btn.optimize") if count == 0 else tr("builder.optimize_one") if count == 1 else tr("builder.optimize", n=count))


def _init_def_builder(window, mode: str, page: QWidget, count: int, with_checks: bool) -> QVBoxLayout:
    """Def cards on top, one action bar below. *mode* ("siege" / "wgb") names the window attributes."""
    v = QVBoxLayout(page)
    v.setContentsMargins(dp(10), dp(10), dp(10), dp(10))
    v.setSpacing(dp(10))

    window._unit_combo_registration_tab = mode
    try:
        rows = [[new_unit_search_combo(window, min_width=0) for _ in range(3)] for _ in range(count)]
    finally:
        window._unit_combo_registration_tab = ""
    checks: List[QCheckBox] = []
    if with_checks:
        checks = [ToggleSwitch() for _ in range(count)]
        for chk in checks:
            chk.setChecked(True)
    setattr(window, f"{mode}_team_combos", rows)
    # In a guild war def the same monster may not appear twice at all, in siege only the same copy is a clash.
    board = DefBoard(
        rows, checks, lead_fn=lambda uid: _guild_lead_text(window, uid),
        twin_key=(lambda uid: uid) if mode == "siege" else (lambda uid: _master_id(window, uid)),
        name_fn=lambda uid: window.monster_db.name_for(_master_id(window, uid)),
    )
    setattr(window, f"{mode}_board", board)
    v.addWidget(board, 1)

    text_box = QWidget()
    text = QVBoxLayout(text_box)
    text.setContentsMargins(0, 0, 0, 0)
    text.setSpacing(0)
    controls: List[QWidget] = []
    summary = QLabel()
    summary.setStyleSheet("font-size: 13pt; font-weight: 700;")
    status = QLabel("—")
    status.setStyleSheet(_status_lbl_style())
    status.setMinimumWidth(1)  # long messages give way to the buttons
    text.addWidget(summary)
    text.addWidget(status)
    setattr(window, f"lbl_{mode}_summary", summary)
    setattr(window, f"lbl_{mode}_validate", status)

    validate = QPushButton(tr("btn.validate_pools"))
    validate.clicked.connect(getattr(window, f"on_validate_{mode}"))
    validate.setEnabled(False)
    validate.setVisible(False)
    text.addWidget(validate)
    setattr(window, f"btn_validate_{mode}", validate)

    if mode == "siege":
        window.chk_siege_block_excluded = ToggleSwitch(tr("chk.siege_block_excluded"))
        window.chk_siege_block_excluded.setToolTip(tr("tooltip.siege_block_excluded"))
        window.btn_take_current_siege = QPushButton(tr("btn.take_siege"))
        window.btn_take_current_siege.setEnabled(False)
        window.btn_take_current_siege.clicked.connect(window.on_take_current_siege)
        controls += [window.chk_siege_block_excluded, window.btn_take_current_siege]

    presets = QPushButton(tr("btn.builds"))
    presets.setEnabled(False)
    presets.setToolTip(tr("tooltip.builds"))
    presets.clicked.connect(getattr(window, f"on_edit_presets_{mode}"))
    controls.append(presets)
    setattr(window, f"btn_edit_presets_{mode}", presets)

    passes = QSpinBox()
    passes.setRange(1, 10)
    passes.setValue(3)
    passes.setToolTip(tr("tooltip.passes"))
    passes.setButtonSymbols(QAbstractSpinBox.UpDownArrows)
    workers = QComboBox()
    window._populate_worker_combo(workers)
    profile = SegmentedChoice([(tr("profile.smart"), "gpu_combo"), (tr("profile.maximum"), "max_quality")])
    profile.currentIndexChanged.connect(window._sync_worker_controls)
    labels = [QLabel(tr(key)) for key in ("label.passes", "label.workers", "label.mode")]
    controls.append(_make_settings_frame(labels[0], passes, labels[1], workers, labels[2], profile))
    setattr(window, f"spin_multi_pass_{mode}", passes)
    setattr(window, f"combo_workers_{mode}", workers)
    setattr(window, f"combo_quality_profile_{mode}", profile)
    for name, label in zip(("passes", "workers", "profile"), labels):
        setattr(window, f"lbl_{mode}_{name}", label)
    window._sync_worker_controls()

    optimize = QPushButton()
    optimize.setEnabled(False)
    optimize.setProperty("primary", True)
    optimize.setStyleSheet(f"font-size: 13pt; padding: {dp(9)}px {dp(22)}px;")
    optimize.clicked.connect(getattr(window, f"on_optimize_{mode}"))
    setattr(window, f"btn_optimize_{mode}", optimize)
    v.addWidget(ActionBar(text_box, controls, optimize))

    if with_checks:
        setattr(window, f"{mode}_optimize_checks", checks)
    board.changed.connect(lambda: refresh_def_summary(window, mode))
    board.changed.connect(lambda: status.setText(tr(f"status.{mode}_ready")))  # the last check no longer applies
    refresh_def_summary(window, mode)
    return v


def init_siege_builder_ui(window) -> None:
    window._all_unit_combos: List[QComboBox] = []
    window._unit_combos_by_tab = {}
    _init_def_builder(window, "siege", window.tab_siege_builder, 10, with_checks=True)


def init_wgb_builder_ui(window) -> None:
    v = _init_def_builder(window, "wgb", window.tab_wgb_builder, 5, with_checks=False)
    window.wgb_preview_cards = SiegeDefCardsWidget()
    window.wgb_preview_cards.setVisible(False)
    v.addWidget(window.wgb_preview_cards, 2)


def init_rta_builder_ui(window) -> None:
    v = QVBoxLayout(window.tab_rta_builder)

    window.box_rta_select = QGroupBox(tr("group.rta_select"))
    v.addWidget(window.box_rta_select, 1)
    box_layout = QVBoxLayout(window.box_rta_select)

    top_row = QHBoxLayout()
    window._unit_combo_registration_tab = "rta"
    try:
        window.rta_add_combo = new_unit_search_combo(window, min_width=350)
    finally:
        window._unit_combo_registration_tab = ""
    top_row.addWidget(window.rta_add_combo, 1)

    window.btn_rta_add = QPushButton(tr("btn.add"))
    window.btn_rta_add.clicked.connect(window._on_rta_add_monster)
    top_row.addWidget(window.btn_rta_add)

    window.btn_rta_remove = QPushButton(tr("btn.remove"))
    window.btn_rta_remove.clicked.connect(window._on_rta_remove_monster)
    top_row.addWidget(window.btn_rta_remove)

    window.btn_take_current_rta = QPushButton(tr("btn.take_rta"))
    window.btn_take_current_rta.setEnabled(False)
    window.btn_take_current_rta.clicked.connect(window.on_take_current_rta)
    top_row.addWidget(window.btn_take_current_rta)

    box_layout.addLayout(top_row)

    window.rta_selected_list = RtaOrderGrid()
    box_layout.addWidget(window.rta_selected_list)

    btn_row = QHBoxLayout()
    v.addLayout(btn_row)

    window.btn_validate_rta = QPushButton(tr("btn.validate"))
    window.btn_validate_rta.setEnabled(False)
    window.btn_validate_rta.clicked.connect(window.on_validate_rta)
    btn_row.addWidget(window.btn_validate_rta)
    window.btn_validate_rta.setVisible(False)

    window.btn_edit_presets_rta = QPushButton(tr("btn.builds"))
    window.btn_edit_presets_rta.setEnabled(False)
    window.btn_edit_presets_rta.setToolTip(tr("tooltip.builds"))
    window.btn_edit_presets_rta.clicked.connect(window.on_edit_presets_rta)
    btn_row.addWidget(window.btn_edit_presets_rta)

    btn_row.addWidget(_vsep())

    window.btn_optimize_rta = QPushButton(tr("btn.optimize"))
    window.btn_optimize_rta.setEnabled(False)
    window.btn_optimize_rta.setProperty("primary", True)
    window.btn_optimize_rta.clicked.connect(window.on_optimize_rta)
    btn_row.addWidget(window.btn_optimize_rta)

    btn_row.addWidget(_vsep())

    window.spin_multi_pass_rta = QSpinBox()
    window.spin_multi_pass_rta.setRange(1, 10)
    window.spin_multi_pass_rta.setValue(3)
    window.spin_multi_pass_rta.setToolTip(tr("tooltip.passes"))
    window.spin_multi_pass_rta.setButtonSymbols(QAbstractSpinBox.UpDownArrows)
    window.lbl_rta_passes = QLabel(tr("label.passes"))
    window.combo_workers_rta = QComboBox()
    window._populate_worker_combo(window.combo_workers_rta)
    window.lbl_rta_workers = QLabel(tr("label.workers"))
    window.combo_quality_profile_rta = QComboBox()
    window.combo_quality_profile_rta.addItem(tr("profile.smart"), "gpu_combo")
    window.combo_quality_profile_rta.addItem(tr("profile.maximum"), "max_quality")
    idx_gpu_rta = window.combo_quality_profile_rta.findData("gpu_combo")
    window.combo_quality_profile_rta.setCurrentIndex(idx_gpu_rta if idx_gpu_rta >= 0 else 0)
    window.combo_quality_profile_rta.currentIndexChanged.connect(window._sync_worker_controls)
    window.lbl_rta_profile = QLabel(tr("label.mode"))
    btn_row.addWidget(_make_settings_frame(
        window.lbl_rta_passes, window.spin_multi_pass_rta,
        window.lbl_rta_workers, window.combo_workers_rta,
        window.lbl_rta_profile, window.combo_quality_profile_rta,
    ))
    window._sync_worker_controls()

    btn_row.addStretch(1)

    window.lbl_rta_validate = QLabel("—")
    window.lbl_rta_validate.setStyleSheet(_status_lbl_style())
    btn_row.addWidget(window.lbl_rta_validate)


def init_off_optimizer_builder_ui(window) -> None:
    from desktop_app.ui.main_window_sections.off_optimizer_actions import restore_state

    v = QVBoxLayout(window.tab_off_optimizer_builder)
    v.setContentsMargins(dp(16), dp(14), dp(16), dp(12))
    v.setSpacing(dp(10))
    window.off_optimizer_turn_effects = {}
    window.off_optimizer_speed_lead_uid = 0
    window.off_optimizer_speed_lead_pct = 0

    select_layout = QHBoxLayout()
    select_layout.setSpacing(dp(12))
    v.addLayout(select_layout)
    window.off_optimizer_combos = []
    window._unit_combo_registration_tab = "off_optimizer"
    try:
        for s in range(4):
            cmb = new_unit_search_combo(window)
            _add_clear_action(cmb)
            card = UnitSlotCard(cmb)
            card.setFixedHeight(dp(68))
            card.setMaximumWidth(dp(380))
            select_layout.addWidget(card, 1)
            window.off_optimizer_combos.append(cmb)
    finally:
        window._unit_combo_registration_tab = ""
    select_layout.addStretch(0)
    btn_row = QHBoxLayout()
    btn_row.setSpacing(dp(8))
    v.addLayout(btn_row)

    window.btn_edit_presets_off_optimizer = QPushButton(tr("btn.builds"))
    window.btn_edit_presets_off_optimizer.setEnabled(False)
    window.btn_edit_presets_off_optimizer.clicked.connect(lambda: _off_on_edit_presets(window))
    btn_row.addWidget(window.btn_edit_presets_off_optimizer)

    btn_row.addWidget(_vsep())

    window.btn_optimize_off_optimizer = QPushButton(tr("btn.optimize"))
    window.btn_optimize_off_optimizer.setEnabled(False)
    window.btn_optimize_off_optimizer.setProperty("primary", True)
    window.btn_optimize_off_optimizer.clicked.connect(lambda: _off_on_optimize(window))
    btn_row.addWidget(window.btn_optimize_off_optimizer)

    window.combo_off_optimizer_strategy = QComboBox()
    window.combo_off_optimizer_strategy.addItem(tr("off.strategy_first_turn"), "first_turn")
    window.combo_off_optimizer_strategy.addItem(tr("off.strategy_boosted"), "boosted_damage")
    window.combo_off_optimizer_strategy.addItem(tr("off.strategy_second_turn"), "second_turn")
    window.combo_workers_off_optimizer = QComboBox()
    window.lbl_off_optimizer_workers = QLabel(tr("label.workers"))  # hidden with its combo outside "Maximum"
    window._populate_worker_combo(window.combo_workers_off_optimizer)
    window.combo_quality_profile_off_optimizer = QComboBox()
    window.combo_quality_profile_off_optimizer.addItem(tr("profile.smart"), "gpu_combo")
    window.combo_quality_profile_off_optimizer.addItem(tr("profile.maximum"), "max_quality")
    idx_gpu = window.combo_quality_profile_off_optimizer.findData("gpu_combo")
    window.combo_quality_profile_off_optimizer.setCurrentIndex(idx_gpu if idx_gpu >= 0 else 0)
    window.combo_quality_profile_off_optimizer.currentIndexChanged.connect(window._sync_worker_controls)
    v.insertWidget(0, _make_settings_frame(
        tr("off.label_strategy"), window.combo_off_optimizer_strategy,
        tr("label.mode"), window.combo_quality_profile_off_optimizer,
        window.lbl_off_optimizer_workers, window.combo_workers_off_optimizer,
    ), 0, Qt.AlignLeft)
    from desktop_app.ui.main_window_sections.off_optimizer_actions import init_deck_picker
    v.insertWidget(0, init_deck_picker(window))
    window._sync_worker_controls()

    btn_row.addStretch(1)
    window.lbl_off_optimizer_validate = QLabel("—")
    window.lbl_off_optimizer_validate.setStyleSheet(_status_lbl_style())
    window.lbl_off_optimizer_validate.setWordWrap(True)
    v.addWidget(window.lbl_off_optimizer_validate)

    window.off_optimizer_tune = None
    window.off_optimizer_opening = QLabel()
    window.off_optimizer_opening.setTextFormat(Qt.TextFormat.RichText)
    window.off_optimizer_opening.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    window.off_optimizer_opening.setWordWrap(True)
    window.off_optimizer_opening.setStyleSheet(
        f"background: {_theme.C['card_bg']}; padding: {dp(10)}px;"
    )
    window.off_optimizer_opening.hide()
    v.addWidget(window.off_optimizer_opening)

    # Shows the last optimization result right in the builder tab.
    window.off_optimizer_result_cards = SiegeDefCardsWidget()
    v.addWidget(window.off_optimizer_result_cards, 1)
    restore_state(window)


def saved_opt_widgets(window, mode: str):
    if mode == "siege":
        return window.saved_siege_combo, window.saved_siege_cards
    if mode == "rta":
        return window.saved_rta_combo, window.saved_rta_cards
    if mode == "off_optimizer":
        return window.saved_off_optimizer_combo, window.saved_off_optimizer_cards
    return window.saved_wgb_combo, window.saved_wgb_cards


def refresh_saved_opt_combo(window, mode: str) -> None:
    combo, _ = window._saved_opt_widgets(mode)
    combo.blockSignals(True)
    current_id = str(combo.currentData() or "")
    combo.clear()
    items = window.opt_store.get_by_mode(mode)
    for opt in items:
        display_name = str(opt.name)
        display_name = display_name.replace(" Opt ", tr("saved.opt_replace"))
        display_name = display_name.replace(" Optimizer ", tr("saved.opt_replace"))
        display_name = display_name.replace("SIEGE Opt", tr("saved.siege_opt"))
        display_name = display_name.replace("WGB Opt", tr("saved.wgb_opt"))
        display_name = display_name.replace("RTA Opt", tr("saved.rta_opt"))
        display_name = display_name.replace("OFF_OPTIMIZER Opt", "Off-Optimierer Optimierung")
        display_name = display_name.replace("SIEGE Optimizer", tr("saved.siege_opt"))
        display_name = display_name.replace("WGB Optimizer", tr("saved.wgb_opt"))
        display_name = display_name.replace("RTA Optimizer", tr("saved.rta_opt"))
        display_name = display_name.replace("OFF_OPTIMIZER Optimizer", "Off-Optimierer Optimierung")
        display_name = display_name.replace("OFF_OPTIMIZER Optimization", "Off-Optimierer Optimierung")
        combo.addItem(f"{display_name}  ({opt.timestamp})", opt.id)
    if current_id:
        idx = combo.findData(current_id)
        if idx >= 0:
            combo.setCurrentIndex(idx)
    combo.blockSignals(False)
    combo.setEnabled(bool(items))
    getattr(window, f"btn_delete_saved_{mode}").setEnabled(bool(items))
    window._on_saved_opt_changed(mode)


def on_saved_opt_changed(window, mode: str) -> None:
    combo, cards = window._saved_opt_widgets(mode)
    oid = str(combo.currentData() or "")
    if not oid:
        cards.show_empty(tr("card.no_saved_result"))
        return
    if not window.account:
        cards.show_empty(tr("card.import_account"))
        return
    opt = window.opt_store.optimizations.get(oid)
    if not opt:
        cards.show_empty(tr("card.no_saved_result"))
        return
    rune_mode = "rta" if mode == "rta" else "siege"
    cards.render_saved_optimization(opt, window.account, window.monster_db, window.assets_dir, rune_mode=rune_mode)


def on_delete_saved_opt(window, mode: str) -> None:
    combo, _ = window._saved_opt_widgets(mode)
    oid = str(combo.currentData() or "")
    if not oid:
        return
    opt = window.opt_store.optimizations.get(oid)
    name = opt.name if opt else oid
    reply = QMessageBox.question(
        window,
        tr("btn.delete"),
        tr("dlg.delete_confirm", name=name),
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    if reply != QMessageBox.Yes:
        return
    try:
        delete_saved_optimization(optimization_id=oid)
    except Exception:
        # Best-effort cloud tombstone; local delete must still complete.
        pass
    window.opt_store.remove(oid)
    window.opt_store.save(window.opt_store_path)
    window._refresh_saved_opt_combo(mode)
