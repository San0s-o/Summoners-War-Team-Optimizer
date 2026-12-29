from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QComboBox, QFileDialog, QMessageBox, QScrollArea, QWidget

from desktop_app.importer.sw_json_importer import load_account_from_data
from desktop_app.domain.models import compute_unit_stats
from desktop_app.domain.presets import SET_NAMES
from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp
from desktop_app.ui.main_window_sections.off_optimizer_actions import clear_result_preview
from desktop_app.ui.widgets.selection_combos import _UnitSearchComboBox
from desktop_app.ui.widgets.unit_slot_card import ELEMENT_ROLE, NAME_ROLE, SPD_ROLE


def on_import(window) -> None:
    path, _ = QFileDialog.getOpenFileName(
        window,
        tr("main.file_dialog_title"),
        str(Path.home()),
        tr("main.file_dialog_filter"),
    )
    if not path:
        return
    window.account_import.import_file(Path(path))


def apply_saved_account(window, account, source_label: str) -> None:
    window.account = account
    window._unit_dropdowns_populated = False
    window._populated_unit_combo_ids = set()
    window._icon_cache = {}
    window._unit_combo_models = {}
    window._unit_combo_index_by_uid = {}
    window._unit_text_cache_by_uid = {}
    window._loaded_current_runes_compare_by_mode = {}
    window._lazy_view_dirty = {
        "siege_raw": True,
        "rta_overview": True,
        "rune_optimization": True,
        "saved_siege": True,
        "saved_wgb": True,
        "saved_rta": True,
        "saved_off_optimizer": True,
    }
    window._off_optimizer_state_restore_pending = True

    window._set_workspace_account_source(source_label)
    clear_result_preview(window)
    window.overview_widget.set_data(account)
    if hasattr(window, "monster_collection_widget"):
        window.monster_collection_widget.set_context(account, window.monster_db, window.assets_dir)
    if hasattr(window, "farming_priority_widget"):
        window.farming_priority_widget.set_context(account, window.monster_db, window.presets, window.assets_dir)

    window._on_tab_changed(window.tabs.currentIndex())

    window.btn_take_current_siege.setEnabled(True)
    window.btn_validate_siege.setEnabled(True)
    window.btn_edit_presets_siege.setEnabled(True)
    window.btn_optimize_siege.setEnabled(True)

    window.btn_validate_wgb.setEnabled(True)
    window.btn_edit_presets_wgb.setEnabled(True)
    window.btn_optimize_wgb.setEnabled(True)

    window.btn_take_current_rta.setEnabled(True)
    window.btn_validate_rta.setEnabled(True)
    window.btn_edit_presets_rta.setEnabled(True)
    window.btn_optimize_rta.setEnabled(True)

    if hasattr(window, "btn_edit_presets_off_optimizer"):
        window.btn_edit_presets_off_optimizer.setEnabled(True)
    if hasattr(window, "btn_optimize_off_optimizer"):
        window.btn_optimize_off_optimizer.setEnabled(True)

    window.lbl_siege_validate.setText(tr("status.siege_ready"))
    window.lbl_wgb_validate.setText(tr("status.wgb_ready"))
    if hasattr(window, "lbl_off_optimizer_validate"):
        window.lbl_off_optimizer_validate.setText(tr("off.ready"))

    window._ensure_siege_team_defaults()
    window._refresh_team_combo()
    window._set_team_controls_enabled(True)

    if hasattr(window, "row_settings_import"):
        from desktop_app.ui.main_window_sections.settings_section import refresh_settings_import_status
        refresh_settings_import_status(window)


def try_restore_snapshot(window) -> None:
    if not window.account_persistence.exists():
        return
    raw = window.account_persistence.load()
    if not raw:
        return
    try:
        account = load_account_from_data(raw)
    except Exception as exc:
        QMessageBox.warning(window, tr("main.snapshot_title"), tr("main.snapshot_failed", exc=exc))
        return
    meta = window.account_persistence.load_meta()
    source_name = str(meta.get("source_name", "")).strip() or tr("main.source_unknown")
    imported_at_raw = str(meta.get("imported_at", "")).strip()
    imported_at = None
    if imported_at_raw:
        try:
            imported_at = datetime.fromisoformat(imported_at_raw)
        except ValueError:
            imported_at = None
    if imported_at is None:
        try:
            imported_at = datetime.fromtimestamp(window.account_persistence.active_snapshot_path().stat().st_mtime)
        except OSError:
            imported_at = None

    if imported_at is not None:
        source_label = f"{source_name} ({imported_at.strftime('%d.%m.%Y %H:%M')})"
    else:
        source_label = source_name
    window._apply_saved_account(account, source_label)

    # Show reminder if import is older than 1 month
    if imported_at is not None:
        from datetime import timedelta
        age = datetime.now() - imported_at
        if age > timedelta(days=30):
            date_str = imported_at.strftime("%d.%m.%Y %H:%M")
            QMessageBox.warning(
                window,
                tr("main.import_outdated_title"),
                tr("main.import_outdated_msg", source=source_name, date=date_str),
            )


def _auto_take_siege_if_empty(window) -> None:
    """If all siege builder combos are still empty after restore, auto-take from account."""
    if not window.account:
        return
    combos = getattr(window, "siege_team_combos", [])
    if not combos:
        return
    has_any = any(
        int(cmb.currentData() or 0) != 0
        for row in combos
        for cmb in row
    )
    if not has_any:
        from desktop_app.ui.main_window_sections.mode_actions import on_take_current_siege
        on_take_current_siege(window)


def icon_for_master_id(window, master_id: int) -> QIcon:
    cached = window._icon_cache.get(int(master_id))
    if cached is not None:
        return cached
    rel = window.monster_db.icon_path_for(master_id)
    if not rel:
        icon = QIcon()
        window._icon_cache[int(master_id)] = icon
        return icon
    path = window.monster_db.asset_path(rel, window.assets_dir)
    icon = QIcon(str(path)) if path is not None else QIcon()
    window._icon_cache[int(master_id)] = icon
    return icon


def rune_set_icon(window, set_id: int) -> QIcon:
    # One icon per set, reused for every rune row (tables ask once per rune).
    cache = getattr(window, "_rune_set_icon_cache", None)
    if cache is None:
        cache = window._rune_set_icon_cache = {}
    if set_id not in cache:
        name = SET_NAMES.get(set_id, "")
        slug = name.lower().replace(" ", "_") if name else str(set_id)
        icon_path = window.assets_dir / "runes" / "sets" / f"{set_id}_{slug}.png"
        cache[set_id] = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
    return cache[set_id]


def unit_text(window, unit_id: int) -> str:
    if not window.account:
        return str(unit_id)
    u = window.account.units_by_id.get(unit_id)
    if not u:
        return f"{unit_id} (—)"
    name = window.monster_db.name_for(u.unit_master_id)
    elem = window.monster_db.element_for(u.unit_master_id)
    return f"{name} ({elem}) | lvl {u.unit_level}"


def unit_text_cached(window, unit_id: int) -> str:
    uid = int(unit_id)
    cached = window._unit_text_cache_by_uid.get(uid)
    if cached is not None:
        return cached
    txt = window._unit_text(uid)
    window._unit_text_cache_by_uid[uid] = txt
    return txt


def populate_combo_with_units(window, cmb: QComboBox) -> None:
    if not window.account:
        return
    model = window._ensure_unit_combo_model(getattr(cmb, "rune_mode", "pve"))
    prev_uid = int(cmb.currentData() or 0)

    cmb.blockSignals(True)
    if isinstance(cmb, _UnitSearchComboBox):
        cmb.set_filter_suspended(True)
        cmb.set_source_model(model)
    else:
        cmb.setModel(model)
    cmb.setModelColumn(0)
    if isinstance(cmb, _UnitSearchComboBox):
        cmb.set_unit_icon_size(QSize(dp(52), dp(52)))
    else:
        cmb.setIconSize(QSize(dp(52), dp(52)))
    idx = cmb.findData(prev_uid, role=Qt.UserRole)
    cmb.setCurrentIndex(idx if idx >= 0 else 0)
    cmb.blockSignals(False)
    if isinstance(cmb, _UnitSearchComboBox):
        cmb.set_filter_suspended(False)
        cmb._clear_filter()
        cmb._sync_line_edit_to_current()  # tells the builder slot about the new portrait and speed


def build_unit_combo_model(window, rune_mode: str = "pve") -> QStandardItemModel:
    """All owned monsters for the builder dropdowns, with the speed they have in *rune_mode*'s runes."""
    model = QStandardItemModel()
    index_by_uid: Dict[int, int] = {}

    placeholder = QStandardItem("—")
    placeholder.setData(0, Qt.UserRole)
    model.appendRow(placeholder)
    index_by_uid[0] = 0

    if window.account:
        # The speed tells apart duplicates (e.g. two Lushen) in the dropdown.
        runes_by_id = window.account.runes_by_id()
        mode_equip = window.account.rune_equip_for_mode(rune_mode)
        runes_by_owner: Dict[int, List[Any]] = {}
        for r in window.account.runes:
            if int(r.occupied_type or 0) == 1 and int(r.occupied_id or 0) > 0:
                runes_by_owner.setdefault(int(r.occupied_id), []).append(r)
        unit_rows: List[Tuple[str, str, int, Any]] = []
        for uid, u in window.account.units_by_id.items():
            name = window.monster_db.name_for(u.unit_master_id)
            elem = window.monster_db.element_for(u.unit_master_id)
            unit_rows.append((name.lower(), elem.lower(), int(uid), u))

        for _, _, uid, u in sorted(unit_rows, key=lambda x: (x[0], x[1], x[2])):
            name = window.monster_db.name_for(u.unit_master_id)
            elem = window.monster_db.element_for(u.unit_master_id)
            window._unit_text_cache_by_uid[int(uid)] = f"{name} ({elem}) | lvl {u.unit_level}"
            worn = [runes_by_id[rid] for rid in mode_equip.get(int(uid), []) if rid in runes_by_id]
            spd = compute_unit_stats(u, worn or runes_by_owner.get(int(uid), []))["SPD"]
            item = QStandardItem(f"{name} ({elem}) · Lv{u.unit_level} · {spd} SPD")
            item.setIcon(window._icon_for_master_id(u.unit_master_id))
            item.setData(int(uid), Qt.UserRole)
            item.setData(elem, ELEMENT_ROLE)
            item.setData(name, NAME_ROLE)
            item.setData(int(spd), SPD_ROLE)
            model.appendRow(item)
            index_by_uid[int(uid)] = model.rowCount() - 1

    window._unit_combo_index_by_uid = index_by_uid
    return model


def ensure_unit_combo_model(window, rune_mode: str = "pve") -> QStandardItemModel:
    if rune_mode not in window._unit_combo_models:
        window._unit_combo_models[rune_mode] = window._build_unit_combo_model(rune_mode)
    return window._unit_combo_models[rune_mode]


def populate_all_dropdowns(window) -> None:
    for cmb in getattr(window, "_all_unit_combos", []):
        window._populate_combo_with_units(cmb)


def _unit_combo_tab_key(window, tab: QWidget | None) -> str:
    if tab is window.tab_siege_builder:
        return "siege"
    if tab is window.tab_wgb_builder:
        return "wgb"
    if tab is window.tab_rta_builder:
        return "rta"
    if tab is getattr(window, "tab_off_optimizer_builder", None):
        return "off_optimizer"
    return ""


def _combos_for_tab(window, tab: QWidget | None) -> List[QComboBox]:
    key = _unit_combo_tab_key(window, tab)
    by_tab = dict(getattr(window, "_unit_combos_by_tab", {}) or {})
    if key and key in by_tab:
        return list(by_tab.get(key) or [])
    return []


def tab_needs_unit_dropdowns(window, tab: QWidget | None) -> bool:
    return tab in (
        window.tab_siege_builder,
        window.tab_wgb_builder,
        window.tab_rta_builder,
        getattr(window, "tab_off_optimizer_builder", None),
    )


def _resolve_active_inner_tab(window, outer_tab) -> QWidget:
    """Falls outer_tab ein Gruppen-Container ist, gibt den aktuell aktiven inneren Tab zurück."""
    for group_attr, inner_attr in [
        ("tab_siege", "siege_inner_tabs"),
        ("tab_wgb", "wgb_inner_tabs"),
        ("tab_rta", "rta_inner_tabs"),
        ("tab_off_optimizer", "off_optimizer_inner_tabs"),
        ("tab_rune_optimization", "rune_art_inner_tabs"),
    ]:
        group = getattr(window, group_attr, None)
        inner = getattr(window, inner_attr, None)
        if outer_tab is group and inner is not None:
            page = inner.currentWidget()
            return page.widget() if isinstance(page, QScrollArea) else page
    return outer_tab


def on_tab_changed(window, index: int) -> None:
    if not window.account:
        return
    outer_tab = window.tabs.widget(index)
    tab = _resolve_active_inner_tab(window, outer_tab)
    if window._tab_needs_unit_dropdowns(tab):
        window._ensure_unit_dropdowns_populated(tab=tab)
    if tab is getattr(window, "tab_off_optimizer_builder", None):
        from desktop_app.ui.main_window_sections.off_optimizer_actions import refresh_decks
        refresh_decks(window)  # the account may have changed since the deck tiles were built
    if tab is window.tab_siege_raw and bool(window._lazy_view_dirty.get("siege_raw", False)):
        window._render_siege_raw()
        window._lazy_view_dirty["siege_raw"] = False
    elif tab is window.tab_rta_overview and bool(window._lazy_view_dirty.get("rta_overview", False)):
        window.rta_overview.set_context(window.account, window.monster_db, window.assets_dir)
        window._lazy_view_dirty["rta_overview"] = False
    elif tab in (
        getattr(window, "tab_rune_sub_runes", None),
        getattr(window, "tab_rune_sub_artifacts", None),
        getattr(window, "tab_rune_sub_relics", None),
    ) and bool(window._lazy_view_dirty.get("rune_optimization", False)):
        window._refresh_rune_artifacts_only()
        window._lazy_view_dirty["rune_optimization"] = False
    elif tab is window.tab_saved_siege and bool(window._lazy_view_dirty.get("saved_siege", False)):
        window._refresh_saved_opt_combo("siege")
        window._lazy_view_dirty["saved_siege"] = False
    elif tab is window.tab_saved_wgb and bool(window._lazy_view_dirty.get("saved_wgb", False)):
        window._refresh_saved_opt_combo("wgb")
        window._lazy_view_dirty["saved_wgb"] = False
    elif tab is window.tab_saved_rta and bool(window._lazy_view_dirty.get("saved_rta", False)):
        window._refresh_saved_opt_combo("rta")
        window._lazy_view_dirty["saved_rta"] = False
    elif tab is getattr(window, "tab_saved_off_optimizer", None) and bool(window._lazy_view_dirty.get("saved_off_optimizer", False)):
        window._refresh_saved_opt_combo("off_optimizer")
        window._lazy_view_dirty["saved_off_optimizer"] = False
    if tab is getattr(window, "tab_off_optimizer_builder", None) and bool(getattr(window, "_off_optimizer_state_restore_pending", False)):
        try:
            from desktop_app.ui.main_window_sections.off_optimizer_actions import restore_state
            restore_state(window)
        except Exception:
            pass
        finally:
            window._off_optimizer_state_restore_pending = False


def ensure_unit_dropdowns_populated(window, tab: QWidget | None = None) -> None:
    if not window.account:
        return
    target_tab = tab if tab is not None else window.tabs.currentWidget()
    combos = _combos_for_tab(window, target_tab)
    if not combos:
        combos = list(getattr(window, "_all_unit_combos", []) or [])
    if not combos:
        window._unit_dropdowns_populated = True
        return
    populated_ids = set(getattr(window, "_populated_unit_combo_ids", set()) or set())
    pending = [cmb for cmb in combos if id(cmb) not in populated_ids]
    if not pending:
        all_combos = list(getattr(window, "_all_unit_combos", []) or [])
        window._unit_dropdowns_populated = bool(all_combos) and len(populated_ids) >= len(all_combos)
        return
    for cmb in pending:
        window._populate_combo_with_units(cmb)
        populated_ids.add(id(cmb))
    window._populated_unit_combo_ids = populated_ids
    all_combos = list(getattr(window, "_all_unit_combos", []) or [])
    window._unit_dropdowns_populated = bool(all_combos) and len(populated_ids) >= len(all_combos)

    # After first population of siege/wgb combos, restore saved team selections.
    # For siege: if no saved selections exist, auto-take from account data.
    tab_key = _unit_combo_tab_key(window, target_tab)
    if tab_key in ("siege", "wgb"):
        try:
            from desktop_app.ui.main_window_sections.mode_actions import restore_team_selections
            restore_team_selections(window, mode=tab_key)
        except Exception:
            pass
        if tab_key == "siege":
            try:
                _auto_take_siege_if_empty(window)
            except Exception:
                pass

