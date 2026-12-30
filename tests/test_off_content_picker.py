"""Off optimizer content tiles, the picker fields of the build editor and the import behind them."""
import json
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QPushButton, QSpinBox

from desktop_app.domain.models import AccountData, Unit
from desktop_app.domain.presets import SET_NAMES
from desktop_app.importer.sw_json_importer import load_account_from_data
from desktop_app.ui.main_window_sections import off_optimizer_actions as off
from desktop_app.ui.main_window_sections import optimizer_context as ctx
from desktop_app.ui.widgets.unit_build_editor_widget import MainstatPicker, SetPicker, UnitBuildEditorWidget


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
        account=account, off_optimizer_combos=combos, combo_off_optimizer_strategy=strategy, spin_off_optimizer_enemy_spd=QSpinBox(),
        lbl_off_optimizer_validate=QLabel(), config_dir=tmp_path, assets_dir=tmp_path, off_optimizer_leader_uid=0,
        off_optimizer_roles={}, off_optimizer_skills={},
        off_optimizer_result_cards=SimpleNamespace(render_from_selections=lambda *_a, **_k: None), off_optimizer_opening=QLabel(),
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
    off.set_units(w, [1, 2, 3, 4])
    off._units_for_action(w)
    assert w.off_content == "arena_off"
    off.set_content(w, "arena_def")
    off._units_for_action(w)
    assert w.off_content == "arena_def"


def test_content_is_restored_also_from_files_that_only_know_the_pool(app, tmp_path):
    w = _window(tmp_path)
    off.set_content(w, "siege_def")
    w.off_optimizer_roles = {1: "damage", 2: ""}
    off.save_state(w)
    off.set_content(w, "arena_off")
    w.off_optimizer_roles = {}
    w.off_optimizer_skills = {}
    off.restore_state(w)
    assert w.off_content == "siege_def" and w.off_optimizer_roles == {1: "damage"}
    (tmp_path / "off_optimizer_selection.json").write_text(json.dumps({"unit_ids": [], "pool_mode": "wgb"}))
    off.restore_state(w)
    assert w.off_content == "wgb_off" and w.off_pool_mode == "wgb"


def test_interserver_defense_is_imported_by_position():
    raw = {"unit_list": [], "defense_deck_info": {"unit_id_list": [1, 2, 3, 4]}, "server_arena_defense_deck_info": {
        "unit_id_list": [{"unit_id": 6, "pos_id": 2}, {"unit_id": 5, "pos_id": 1}, {"unit_id": 0, "pos_id": 3}]}}
    acc = load_account_from_data(raw)
    assert acc.server_arena_defense_unit_list == [5, 6]
    assert acc.arena_defense_unit_list == [1, 2, 3, 4]


def _import_with_decks():
    """Units 1 and 2 are two copies of one monster that take turns wearing the same rune."""
    def unit(uid):
        return {"unit_id": uid, "unit_master_id": 30001, "unit_level": 40, "class": 6, "con": 700, "atk": 700, "def": 700,
                "spd": 100, "resist": 15, "accuracy": 0, "critical_rate": 15, "critical_damage": 50, "runes": [], "artifacts": []}

    def rune(rid, spd):
        return {"rune_id": rid, "slot_no": 2, "set_id": 1, "rank": 5, "class": 6, "upgrade_curr": 15, "pri_eff": [8, spd],
                "prefix_eff": [0, 0], "sec_eff": [], "occupied_type": 0, "occupied_id": 0}

    def artifact(aid):
        return {"rid": aid, "occupied_id": 0, "slot": 0, "type": 1, "attribute": 1, "pri_effect": [100, 1500], "sec_effects": []}

    def deck(kind, seq, uid, rid, arts):
        return {"deck_type": kind, "deck_seq": seq, "unit_id_list": [uid, 0, 0],
                "equip": [{"unit_id": uid, "rune_id_list": [rid], "artifact_id_list": arts}]}

    return load_account_from_data({
        "unit_list": [unit(1), unit(2)], "runes": [rune(11, 42), rune(12, 30)], "artifacts": [artifact(21), artifact(22)],
        "deck_list": [deck(22, 1, 1, 11, [21]), deck(22, 2, 2, 11, [22]), deck(1, 1, 1, 12, []), deck(6, 1, 1, 0, [])],
        "defense_deck_info": deck(0, 0, 2, 12, [21]),
    })


def test_every_ingame_deck_keeps_its_own_equipment():
    acc = _import_with_decks()

    def worn(uid, deck):
        return [r.rune_id for r in acc.equipped_runes_for(uid, deck)], [a.artifact_id for a in acc.equipped_artifacts_for(uid, deck).values()]

    assert worn(1, "deck_22_1") == ([11], [21]) and worn(2, "deck_22_2") == ([11], [22])  # one rune, both copies
    assert worn(2, "deck_22_1") == ([], []) and worn(1, "deck_1_1") == ([12], []) and worn(2, "arena_def") == ([12], [21])
    assert set(acc.deck_equip) == {"deck_22_1", "deck_22_2", "deck_1_1", "arena_def"}


def test_loaded_deck_decides_the_equipment_until_the_content_changes(app, tmp_path):
    w = _window(tmp_path)
    shown = []
    w.off_optimizer_result_cards = SimpleNamespace(render_from_selections=lambda teams, *_a, **k: shown.append((teams, k)))
    w.account = _import_with_decks()
    w.account.attack_decks[22].append((3, [1]))  # a deck without saved equipment
    assert ctx.off_rune_mode(w) == "siege"
    off._load_deck(w, 2, [2])
    assert ctx.off_rune_mode(w) == "deck_22_2" and {c.rune_mode for c in w.off_optimizer_combos} == {"deck_22_2"}
    teams, k = shown[-1]
    assert teams == [[2]] and [r.rune_id for r in k["rune_overrides"][2]] == [11]
    assert [a.artifact_id for a in k["artifact_overrides"][2]] == [22]
    off.save_state(w)
    off.set_content(w, "wgb_off")
    assert ctx.off_rune_mode(w) == "siege"
    off.restore_state(w)
    assert ctx.off_rune_mode(w) == "deck_22_2"
    off._load_deck(w, 3, [1])
    assert ctx.off_rune_mode(w) == "siege"


@pytest.mark.parametrize("key, value, shown", [("SPD", 0, 200), ("SPD", 150, 200), ("CR", 85, 70)])
@pytest.mark.parametrize("clicks", [1, 2])
def test_minimum_can_be_typed_right_after_a_click(app, key, value, shown, clicks):
    spin = UnitBuildEditorWidget._make_min_stat_spin(key, value)
    spin.setSpecialValueText("kein Min")
    spin.show()
    spin.activateWindow()
    edit = spin.lineEdit()
    for _ in range(clicks if not value else 1):  # a second click into a number places the cursor, as everywhere
        QTest.mouseClick(edit, Qt.LeftButton, pos=edit.rect().center())
        app.processEvents()
        QTest.qWait(QApplication.doubleClickInterval() + 20 if clicks > 1 else 0)
    QTest.keyClicks(app.focusWidget(), str(shown))
    assert spin.value() == shown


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
