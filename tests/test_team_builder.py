"""Builder cards, the values they show, and the set chips of the monster cards."""
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QIcon, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QApplication

from desktop_app.domain.models import AccountData, Rune, Unit
from desktop_app.domain.presets import set_progress
from desktop_app.i18n import tr
from desktop_app.ui.main_window_sections import account_units_section as units
from desktop_app.ui.siege_cards_widget import _STAR_SLOTS, RuneStar
from desktop_app.ui.widgets.def_board import DefBoard, ToggleSwitch
from desktop_app.ui.widgets.selection_combos import _UnitSearchComboBox

VIOLENT, WILL, DESPAIR, SHIELD, INTANGIBLE = 13, 15, 10, 16, 25


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def _spd_rune(rune_id, spd, owner=0):
    return Rune(rune_id=rune_id, slot_no=2, set_id=WILL, rank=6, rune_class=6, upgrade_curr=15, pri_eff=(8, spd),
                prefix_eff=(0, 0), sec_eff=[], occupied_type=1 if owner else 0, occupied_id=owner)


def _account():
    account = AccountData(units_by_id={
        uid: Unit(uid, 30000 + uid, 1, 40, 6, 700, 700, 700, 100, 15, 0, 15, 50) for uid in range(1, 40)
    })
    account.runes = [_spd_rune(1, 10, owner=1), _spd_rune(2, 42)]
    account.guild_rune_equip = {1: [2]}
    return account


def test_builder_shows_the_speed_of_the_runes_that_content_uses(app):
    window = SimpleNamespace(
        account=_account(), _unit_text_cache_by_uid={}, _icon_for_master_id=lambda _mid: QIcon(),
        monster_db=SimpleNamespace(name_for=lambda mid: f"M{mid}", element_for=lambda _mid: "Fire"),
    )

    def spd(mode, uid):
        model = units.build_unit_combo_model(window, mode)
        row = window._unit_combo_index_by_uid[uid]
        assert f"{model.item(row).data(units.SPD_ROLE)} SPD" in model.item(row).text()
        return model.item(row).data(units.SPD_ROLE)

    assert spd("pve", 1) == 110
    assert spd("siege", 1) == 142
    assert spd("siege", 2) == 100  # nothing equipped anywhere


def test_only_complete_sets_count_as_active():
    assert set_progress([VIOLENT] * 3 + [WILL] * 3) == [(WILL, 3, 2, True), (VIOLENT, 3, 4, False)]
    # one Intangible rune completes the one set that lacks a single piece
    assert set_progress([DESPAIR] * 4 + [INTANGIBLE, SHIELD]) == [
        (DESPAIR, 4, 4, True), (SHIELD, 1, 2, True), (INTANGIBLE, 1, 1, True)]
    ambiguous = set_progress([DESPAIR] * 3 + [INTANGIBLE, SHIELD, WILL])  # three sets lack one piece
    assert not any(active for _sid, _worn, _needed, active in ambiguous)


def _board(checks=True):
    combos = []
    model = QStandardItemModel()
    for uid, name in enumerate(("-", "Sylvia", "Brita", "Kumar", "Morris")):
        item = QStandardItem(f"{name} (Dark) · Lv40 · {200 + uid} SPD")
        for role, value in ((Qt.UserRole, uid), (units.NAME_ROLE, name), (units.SPD_ROLE, 200 + uid), (units.ELEMENT_ROLE, "Dark")):
            item.setData(value, role)
        model.appendRow(item)
    for _ in range(4):
        row = [_UnitSearchComboBox() for _ in range(3)]
        for cmb in row:
            cmb.set_source_model(model)
            cmb.clear_selection()
        combos.append(row)
    switches = [ToggleSwitch() for _ in range(4)] if checks else []
    for chk in switches:
        chk.setChecked(True)
    names = {1: "Sylvia", 2: "Brita", 3: "Kumar", 4: "Morris"}
    return DefBoard(combos, switches, lead_fn=lambda uid: f"Lead {uid}", twin_key=lambda uid: uid, name_fn=names.get)


def _visible(board):
    return [card.number for card in board.cards if not card.isHidden()]


def test_def_board_folds_empty_defs_and_flags_twins(app):
    board = _board()
    assert _visible(board) == [1] and not board.add_tile.isHidden()  # an empty builder starts with one def
    first, second = board.cards[0], board.cards[1]
    first.combos[0].setCurrentIndex(1)
    assert first.combos[0].lineEdit().text() == "Sylvia" and first.slots[0].speed.text() == "201 SPD"
    assert first.lead.text() == "Lead 1"

    board.add_tile.click()
    assert _visible(board) == [1, 2]
    second.combos[2].setCurrentIndex(1)
    assert second.twin.text() and not second.twin.isHidden() and first.twin.isHidden()

    first.check.setChecked(False)
    assert not first.is_active() and not first.paused.isHidden()
    first.remove_button.click()
    assert _visible(board) == [2] and first.unit_ids() == [] and second.twin.isHidden()


def test_rune_star_shows_the_values_of_the_slot_under_the_mouse(app, tmp_path):
    star = RuneStar(tmp_path, {2: _spd_rune(1, 42)}, 232)
    slots = [QPoint(star.width() * x // 232, star.height() * y // 248) for x, y in _STAR_SLOTS]
    assert [star.slot_at(pos) for pos in slots] == [1, 2, 3, 4, 5, 6]
    assert "42" in star.tooltip_at(slots[1])
    assert star.tooltip_at(slots[0]) == tr("artifact.no_rune")
    assert star.tooltip_at(star.rect().center()) == ""
