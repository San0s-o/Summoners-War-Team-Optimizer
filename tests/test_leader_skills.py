"""Leader skills: every stat counts, but only where the skill works in the game."""
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from desktop_app.domain.models import AccountData, Rune, Unit, compute_unit_stats
from desktop_app.domain.monster_db import LeaderSkill, lead_counts, leader_bonus
from desktop_app.domain.optimization_store import OptimizationStore
from desktop_app.ui import siege_cards_widget
from desktop_app.ui.main_window_sections import mode_actions, stats_helpers
from desktop_app.ui.siege_cards_widget import LeadPicker, _build_stat_breakdown, lead_text

UNIT = Unit(1, 10001, 1, 40, 6, 700, 900, 600, 100, 15, 0, 15, 50)
LEADS = {  # by master id: one for Arena, one for guild content, one for everywhere, one for water monsters
    10001: LeaderSkill("DEF%", 44, "Arena", ""),
    10002: LeaderSkill("SPD%", 24, "Guild", ""),
    10003: LeaderSkill("ATK%", 33, "General", ""),
    10004: LeaderSkill("HP%", 50, "Element", "Water"),
}
ELEMENTS = {10001: "Wind", 10002: "Water", 10003: "Fire", 10004: "Water"}


@pytest.mark.parametrize("area, pools", [
    ("Arena", {"arena", "rta"}), ("Guild", {"siege", "wgb"}), ("General", {"arena", "rta", "siege", "wgb"}),
    ("Element", {"arena", "rta", "siege", "wgb"}), ("Dungeon", set()),
])
def test_lead_counts_where_the_skill_works(area, pools):
    lead = LeaderSkill("HP%", 33, area, "")
    assert {p for p in ("arena", "rta", "siege", "wgb") if lead_counts(lead, p)} == pools
    assert not lead_counts(None, "arena")


def test_leader_bonus_covers_every_stat_and_the_element():
    def bonus(stat, amount, element=""):
        return leader_bonus(LeaderSkill(stat, amount, "General", element), UNIT, "Fire")

    assert [bonus(s, 33) for s in ("HP%", "ATK%", "DEF%", "SPD%")] == [{"HP": 3465}, {"ATK": 297}, {"DEF": 198}, {"SPD": 33}]
    assert [bonus(s, 24) for s in ("CR%", "CD%", "RES%", "ACC%")] == [{"CR": 24}, {"CD": 24}, {"RES": 24}, {"ACC": 24}]
    assert bonus("HP%", 50, "Fire") == {"HP": 5250} and bonus("HP%", 50, "Water") == {}


def test_cards_add_the_lead_only_in_battle():
    rune = Rune(1, 1, 1, 5, 6, 15, (1, 2448), (0, 0), [], 1, 1, 5)
    stats = compute_unit_stats(UNIT, [rune], sky_tribe_totem_spd_pct=15)
    card = _build_stat_breakdown(UNIT, [], stats, {"HP": 3465}, 15)
    assert (card["HP"]["total"], card["HP"]["total_leader"]) == (12948, 16413)
    card = _build_stat_breakdown(UNIT, [], stats, {"SPD": 24}, 15)
    assert (card["SPD"]["total"], card["SPD"]["total_leader"], card["SPD"]["battle"]) == (100, 124, 139)


def _window(pool="siege", mode="", leader=0):
    units = {i: Unit(i, 10000 + i, 1, 40, 6, 700, 900, 600, 100, 15, 0, 15, 50) for i in (1, 2, 3, 4)}
    window = SimpleNamespace(
        account=AccountData(units_by_id=units), off_pool_mode=pool, _result_mode_context=mode, off_optimizer_leader_uid=leader,
        monster_db=SimpleNamespace(leader_skill_for=LEADS.get, element_for=ELEMENTS.get, name_for=str),
    )
    window._team_leader_skill = lambda ids: stats_helpers.team_leader_skill(window, ids)
    window._unit_leader_bonus = lambda uid, ids: stats_helpers.unit_leader_bonus(window, uid, ids)
    return window


def test_off_optimizer_uses_the_chosen_leader_where_the_skill_works():
    team = [1, 2, 3, 4]

    def stats(uid, **k):
        return stats_helpers.unit_final_stats_values(_window(mode="off_optimizer", **k), uid, team, {})

    assert stats(3, pool="arena", leader=3)["ATK"] == 1197 and stats(3, leader=3)["ATK"] == 1197
    assert stats(3, pool="arena")["DEF"] == 864 and stats(3)["DEF"] == 600  # slot 1 leads: Arena only
    assert stats(3, leader=2)["SPD"] == 124 and stats(3, pool="arena", leader=2)["SPD"] == 100  # guild only
    assert stats(2, leader=4)["HP"] == 15750 and stats(3, leader=4)["HP"] == 10500  # water monsters only


def test_rta_does_not_give_everyone_the_first_picks_lead():
    """The leader is only known after the draft."""
    window = _window(mode="rta")
    assert window._unit_leader_bonus(1, [3, 1]) == {}
    window._result_mode_context = ""
    assert window._unit_leader_bonus(1, [3, 1]) == {"ATK": 297}
    LEADS_CR = {10003: LeaderSkill("CR%", 24, "General", "")}
    window.monster_db.leader_skill_for = LEADS_CR.get
    assert mode_actions.leader_overcap_bonus_by_uid(window, "siege", [[3, 1]]) == {3: {"CR": 24}, 1: {"CR": 24}}
    assert mode_actions.leader_overcap_bonus_by_uid(window, "rta", [[3, 1]]) == {}


def test_rta_picker_offers_every_lead_that_works_there(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    window, picker, seen = _window(), LeadPicker(), []
    picker.changed.connect(lambda: seen.append(picker.lead()))
    picker.fill([1, 2, 3, 4], window.account, window.monster_db)
    assert [picker._box.itemData(i) and picker._box.itemData(i).stat for i in range(picker._box.count())] == [None, "ATK%", "DEF%", "HP%"]
    picker._box.setCurrentIndex(1)
    picker.fill([3], window.account, window.monster_db)  # keeps the choice
    assert picker.lead().stat == "ATK%" and [lead.stat for lead in seen] == ["ATK%"] and app
    monkeypatch.setattr(siege_cards_widget, "tr", lambda _key, **texts: " ".join(str(v) for v in texts.values()))
    assert lead_text(LEADS[10003]).endswith("33") and lead_text(LEADS[10004]).endswith("50 (Water)")


def test_saved_result_remembers_its_leader_and_content(tmp_path):
    store = OptimizationStore()
    oid = store.upsert("off_optimizer", "x", [[1, 2, 3]], [], leaders=[3], pool="arena").id
    store.save(tmp_path / "o.json")
    saved = OptimizationStore.load(tmp_path / "o.json").optimizations[oid]
    assert saved.leaders == [3] and saved.pool == "arena"
