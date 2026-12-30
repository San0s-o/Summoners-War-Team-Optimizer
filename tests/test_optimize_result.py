"""Result window: every monster is compared with what it wears now in the chosen team."""
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QWidget

from desktop_app.domain.models import AccountData, Artifact, Rune, Unit
from desktop_app.domain.optimization_store import OptimizationStore, SavedUnitResult
from desktop_app.domain.skill_damage import ATK_SKILL
from desktop_app.engine.greedy_optimizer import GreedyUnitResult
from desktop_app.ui.dialogs import optimize_result_dialog as dialog
from desktop_app.ui import siege_cards_widget
from desktop_app.ui.widgets.card_grid import CardStrip
from desktop_app.ui.main_window_sections import builders_and_saved, results_section, stats_helpers


class _Window(QWidget):
    """The parts of the main window the result window asks for."""

    def __init__(self, account, assets_dir):
        super().__init__()
        self.account, self.assets_dir, self.off_pool_mode, self.off_deck = account, assets_dir, "siege", "deck_22_1"
        self.off_optimizer_leader_uid = 0
        self.monster_db = SimpleNamespace(element_for=lambda _mid: "Fire", leader_skill_for=lambda _mid: None, skill_formulas={})
        self.off_optimizer_skills = {}
        self._unit_icon_for_unit_id = lambda _uid: QIcon()
        self._monster_name_for_unit_id = lambda uid: f"M{uid}"
        self._spd_from_stat_tuple = lambda stat: 0
        self._team_leader_skill = lambda ids: stats_helpers.team_leader_skill(self, ids)
        self._unit_leader_bonus = lambda uid, ids: stats_helpers.unit_leader_bonus(self, uid, ids)
        self._unit_totem_bonus = lambda uid: stats_helpers.unit_totem_bonus(self, uid)
        self._unit_base_stats = lambda uid: stats_helpers.unit_base_stats(self, uid)
        self._unit_final_stats_values = lambda *a: stats_helpers.unit_final_stats_values(self, *a)


def _rune(rid, slot, main, upgrade=15):
    return Rune(rune_id=rid, slot_no=slot, set_id=1, rank=5, rune_class=6, upgrade_curr=upgrade, pri_eff=main,
                prefix_eff=(0, 0), sec_eff=[], occupied_type=0, occupied_id=0)


@pytest.fixture
def shown(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    units = {uid: Unit(uid, 30000 + uid, 1, 40, 6, 700, 700, 700, 100, 15, 0, 15, 50) for uid in (1, 2, 3)}
    runes = [_rune(11, 2, (8, 42)), _rune(12, 4, (4, 63)), _rune(13, 4, (10, 68), upgrade=12)]
    artifacts = [Artifact(rid, 0, 1, 1, 1, 5, 15, 5, main) for rid, main in ((21, (100, 1500)), (22, (101, 100)))]
    account = AccountData(units_by_id=units, runes=runes, artifacts=artifacts)
    account.deck_equip = {"deck_22_1": ({1: [11, 12], 2: [13]}, {1: [21]})}
    opened = []
    monkeypatch.setattr(dialog.OptimizeResultDialog, "exec", lambda self: opened.append(self))
    window = _Window(account, tmp_path)
    results = [
        GreedyUnitResult(1, True, "", runes_by_slot={2: 11, 4: 13}, artifacts_by_type={1: 22}),
        GreedyUnitResult(2, False, "keine passenden Runen"),
        GreedyUnitResult(3, True, "", runes_by_slot={4: 12}),
    ]
    results_section.show_optimize_results(window, "Off", "ok\nDetails", results, mode="off_optimizer")
    [dlg] = opened
    yield dlg, app
    dlg.close()


def _member(dlg, i):
    return dlg.members.model().index(i, 0).data(Qt.UserRole)


def test_result_is_compared_with_the_gear_of_the_loaded_deck(shown):
    dlg, _app = shown
    first, _failed, third = (_member(dlg, i) for i in range(3))
    assert (first.before["SPD"], first.after["SPD"]) == (142, 142)
    assert first.before["ATK"] - first.after["ATK"] == int(700 * 0.63) - 100  # ATK% rune out, ATK artifact in
    assert first.before["HP"] - first.after["HP"] == 1500  # the old artifact
    assert first.after["CD"] == 50 + 80  # the +12 rune counts as +15
    damage = first.metrics[1]
    assert damage.now == ATK_SKILL.amount(first.after) and damage.before == ATK_SKILL.amount(first.before)
    assert third.before == {} and third.metrics[0].before is None  # wears nothing in this team: nothing to compare


def test_cards_say_what_stays_and_whom_to_take_the_rest_from(shown):
    dlg, _app = shown
    old, new = (panel._runes.model()._rows for panel in (dlg._old_gear, dlg._new_gear))
    assert len(old) == len(new) == 6  # every slot at the same place on both sides, empty ones too
    assert old[0].card is None and new[0].card is None
    assert old[1].kept and new[1].kept and new[1].card.change is None
    assert (new[1].card.monster_uid, new[1].card.monster) == (1, dialog.tr("result.stays"))
    swapped = new[3].card
    assert old[3].card.rune.rune_id == 12 and not old[3].kept and not new[3].kept
    assert swapped.change == swapped.eff - old[3].card.eff
    assert (swapped.monster_uid, swapped.monster, swapped.level) == (2, "M2", "+12→15")
    dlg.members.setCurrentIndex(dlg.members.model().index(1, 0))
    assert dlg._sheet.isHidden() and "keine passenden Runen" in dlg._error.text()
    dlg.members.setCurrentIndex(dlg.members.model().index(2, 0))
    assert not dlg._sheet.isHidden() and not any(slot.card for slot in dlg._old_gear._runes.model()._rows)
    only = dlg._new_gear._runes.model()._rows[3].card
    assert only.rune.rune_id == 12 and only.change is None


def test_saved_team_shows_the_values_of_the_result_window(shown, tmp_path, monkeypatch):
    dlg, _app = shown
    window = dlg._window
    window.account.sky_tribe_totem_spd_pct = 15
    window.monster_db.name_for = lambda mid: f"M{mid - 30000}"
    monkeypatch.setattr(siege_cards_widget, "_skills_for", lambda *_a: [])
    monkeypatch.setattr(siege_cards_widget, "_icon_for", lambda *_a: QIcon())
    results = [SavedUnitResult(1, {2: 11, 4: 13}, {1: 22}), SavedUnitResult(3, {4: 12})]
    store = OptimizationStore()
    store.upsert("off_optimizer", "x", [[1, 3]], results, pool="siege", deck="deck_22_1")
    store.save(tmp_path / "saved.json")
    [saved] = OptimizationStore.load(tmp_path / "saved.json").optimizations.values()
    assert builders_and_saved._saved_opt_label(window, saved).startswith("M1 · M3 – ")
    cards = siege_cards_widget.SiegeDefCardsWidget(battle=True, show_runes=True)
    cards.render_saved_optimization(saved, window.account, window.monster_db, tmp_path, rune_mode="siege")
    first, third = cards._panels[0].columns
    after = window._unit_final_stats_values(1, [1, 3], {1: {2: 11, 4: 13}}, {1: {1: 22}})
    before = window._unit_final_stats_values(1, [1, 3], {1: {2: 11, 4: 12}}, {1: {1: 21}})
    assert first._values[True] == after and after["CD"] == 130 and after["SPD"] == 157  # +12 as +15, SPD tower
    assert first._worn_values[True] == before
    tiles = dict(zip(after, first._tiles))
    assert tiles["HP"]._bonus.text() == "▼ 1.500" and tiles["SPD"]._bonus.text() == ""
    assert third._worn_values is None and not any(tile._bonus.text() for tile in third._tiles)
    cards._battle_switch.setChecked(False)
    assert first.value("SPD") == 142  # as in the monster profile

    # the same cards as on the right of the result window: every slot, from whom it comes and what it gains
    mine, others = ([strip.model()._rows for strip in column.findChildren(CardStrip)] for column in (first, third))
    expected = [slot.card for slot in dlg._new_gear._runes.model()._rows]
    assert [slot.card for slot in mine[0]] == expected and expected[3].monster == "M2"
    assert len(mine[1]) == 2 and mine[1][0].card.change is not None and mine[1][1].card is None
    assert not any(slot.kept for slot in mine[0])  # nothing to compare with here, so nothing is dimmed
    assert [bool(slot.card) for slot in others[0]] == [False, False, False, True, False, False]
