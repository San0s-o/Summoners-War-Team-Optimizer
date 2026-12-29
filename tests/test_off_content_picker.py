"""Off optimizer content tiles, the picker fields of the build editor and the import behind them."""
import json
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QPushButton

from desktop_app.domain.models import AccountData, Unit
from desktop_app.domain.presets import SET_NAMES
from desktop_app.importer.sw_json_importer import load_account_from_data
from desktop_app.ui.main_window_sections import off_optimizer_actions as off
from desktop_app.ui.widgets.unit_build_editor_widget import MainstatPicker, SetPicker


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def _window(tmp_path):
    units = {uid: Unit(uid, 30000 + uid, 1, 40, 6, 700, 700, 700, 100, 15, 0, 15, 50) for uid in range(1, 10)}
    account = AccountData(units_by_id=units)
    account.attack_decks = {22: [(1, [1, 2, 3]), (2, [4, 5, 99])], 1: [(1, [1, 2, 3, 4])]}  # 99 is not owned any more
    account.guildsiege_defense_unit_list = [4, 5, 6]
    account.arena_defense_unit_list = [1, 2, 3, 4]
    account.server_arena_defense_unit_list = [5, 6, 7, 8]
    combos = []
    for _ in range(4):
        combo = QComboBox()
        for uid in range(0, 10):
            combo.addItem(str(uid), uid)
        combos.append(combo)
    strategy = QComboBox()
    strategy.addItem("first", "first_turn")
    window = SimpleNamespace(
        account=account, off_optimizer_combos=combos, combo_off_optimizer_strategy=strategy,
        lbl_off_optimizer_validate=QLabel(), config_dir=tmp_path,
        monster_db=SimpleNamespace(element_for=lambda _mid: "Fire", name_for=str),
        _unit_icon_for_unit_id=lambda _uid: QIcon(),
    )
    window.box = off.init_deck_picker(window)
    off.refresh_decks(window)
    return window


def _deck_buttons(window):
    return [w for w in window.box.findChildren(QPushButton, "offDeckTile") if not w.isHidden()]


def test_content_tiles_count_teams_and_choose_the_pool(app, tmp_path):
    w = _window(tmp_path)
    assert {key: tile.count for key, tile in w.off_content_tiles.items()} == {
        "arena_off": 1, "arena_def": 1, "server_def": 1, "siege_off": 2, "siege_def": 1, "wgb_off": 0,
    }
    assert w.off_pool_mode == "siege" and not _deck_buttons(w)
    w.off_content_tiles["server_def"].click()
    assert w.off_pool_mode == "arena" and len(_deck_buttons(w)) == 1
    w.off_content_tiles["wgb_off"].click()  # no decks, but its pool must stay selectable
    assert w.off_pool_mode == "wgb" and not _deck_buttons(w)
    assert [k for k, t in w.off_content_tiles.items() if t.isChecked()] == ["wgb_off"]


def test_loading_a_deck_folds_the_list_and_keeps_the_content(app, tmp_path):
    w = _window(tmp_path)
    w.off_content_tiles["siege_off"].click()
    assert len(_deck_buttons(w)) == 2
    _deck_buttons(w)[1].click()
    assert off.collect_off_optimizer_unit_ids(w) == [4, 5]
    assert not _deck_buttons(w) and w.off_content_tiles["siege_off"].isChecked()
    w.off_content_tiles["siege_off"].click()  # the chosen tile opens and closes its own list
    assert len(_deck_buttons(w)) == 2
    w.off_content_tiles["siege_off"].click()
    assert not _deck_buttons(w) and w.off_content_tiles["siege_off"].isChecked()


def test_four_monsters_switch_to_arena_but_keep_an_arena_defense(app, tmp_path):
    w = _window(tmp_path)
    off._set_units(w, [1, 2, 3, 4])
    off._units_for_action(w)
    assert w.off_content == "arena_off"
    off.set_content(w, "arena_def")
    off._units_for_action(w)
    assert w.off_content == "arena_def"


def test_content_is_restored_also_from_files_that_only_know_the_pool(app, tmp_path):
    w = _window(tmp_path)
    off.set_content(w, "siege_def")
    off.save_state(w)
    off.set_content(w, "arena_off")
    off.restore_state(w)
    assert w.off_content == "siege_def"
    (tmp_path / "off_optimizer_selection.json").write_text(json.dumps({"unit_ids": [], "pool_mode": "wgb"}))
    off.restore_state(w)
    assert w.off_content == "wgb_off" and w.off_pool_mode == "wgb"


def test_interserver_defense_is_imported_by_position():
    raw = {"unit_list": [], "defense_deck_info": {"unit_id_list": [1, 2, 3, 4]}, "server_arena_defense_deck_info": {
        "unit_id_list": [{"unit_id": 6, "pos_id": 2}, {"unit_id": 5, "pos_id": 1}, {"unit_id": 0, "pos_id": 3}]}}
    acc = load_account_from_data(raw)
    assert acc.server_arena_defense_unit_list == [5, 6]
    assert acc.arena_defense_unit_list == [1, 2, 3, 4]


def test_set_picker_offers_every_set_and_locks_the_other_size(app):
    picker = SetPicker("Set 1")
    picker.open_popup()
    assert set(picker._tiles) == set(SET_NAMES) - SetPicker.EXCLUDED_SET_IDS
    changes = []
    picker.selection_changed.connect(lambda: changes.append(picker.checked_ids()))
    picker._tiles[13].click()
    assert picker.checked_ids() == [13] and picker.selected_size() == 4
    assert picker._tiles[5].isEnabled() and not picker._tiles[15].isEnabled()
    picker._tiles[13].click()
    assert picker.checked_ids() == [] and picker._tiles[15].isEnabled()
    assert changes == [[13], []]


def test_picker_field_chips_remove_and_clear(app):
    picker = MainstatPicker(4)
    picker.set_checked_values(["CD", "CR", "ACC"])  # ACC can't roll on slot 4
    assert picker.checked_values() == ["CR", "CD"]
    picker.mark_community_suggestions()
    assert picker.suggested == {"CR", "CD"}
    chip = next(b for b in picker.findChildren(QPushButton) if b.property("pickerKey") == "CR" and not b.isHidden())
    assert chip.property("communitySuggestion")
    chip.click()
    assert picker.checked_values() == ["CD"] and picker.suggested == {"CD"}
    picker.clear_button.click()
    assert picker.checked_values() == [] and picker.clear_button.isHidden()


def test_picker_field_opens_by_keyboard_unless_disabled(app):
    picker = SetPicker("Set 3")
    picker.setEnabled(False)
    picker.open_popup()
    assert picker._popup is None
    picker.setEnabled(True)
    picker.show()
    QTest.keyClick(picker, Qt.Key_Space)
    assert picker._popup.isVisible()
    picker._popup.hide()
