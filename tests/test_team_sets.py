"""Fight, Tolerance, ... sets work for the whole team: shown values and the solver's cap and damage calculation."""
from types import SimpleNamespace

from desktop_app.domain.models import AccountData, Rune, Unit, team_set_bonus
from desktop_app.domain.presets import Build, BuildStore
from desktop_app.engine.greedy_optimizer import GreedyRequest, GreedyUnitResult, _team_set_bonus
from desktop_app.ui.main_window_sections import stats_helpers

FIGHT, TOLERANCE = 19, 23


def _account():
    """Monster 1 wears two Fight sets, monster 2 one Tolerance set and a single Fight rune."""
    units = {uid: Unit(uid, uid, 1, 40, 6, 700, 1000, 700, 100, 15, 0, 15, 50) for uid in (1, 2)}
    sets = {1: [FIGHT] * 4, 2: [TOLERANCE, TOLERANCE, FIGHT]}
    runes = [Rune(uid * 10 + slot, slot, sid, 5, 6, 15, (0, 0), (0, 0), [], 0, 0, 5)
             for uid, worn in sets.items() for slot, sid in enumerate(worn, 1)]
    return AccountData(units_by_id=units, runes=runes)


def _gear(uid):
    return {slot: uid * 10 + slot for slot in range(1, 5 if uid == 1 else 4)}


def test_only_completed_sets_count_and_they_stack():
    unit = _account().units_by_id[1]
    assert team_set_bonus(unit, [[FIGHT] * 4, [TOLERANCE, TOLERANCE, FIGHT]]) == {"ATK": 160, "RES": 10}
    assert team_set_bonus(unit, [[FIGHT], [FIGHT]]) == {}  # a set is not shared between monsters


def test_result_window_values_include_the_teams_sets():
    account = _account()
    window = SimpleNamespace(account=account, _unit_leader_bonus=lambda *_a: {"ATK": 100}, _result_mode_context="off_optimizer")
    gear = {uid: _gear(uid) for uid in (1, 2)}
    stats = stats_helpers.unit_final_stats_values(window, 2, [1, 2], gear)
    assert (stats["ATK"], stats["RES"]) == (1000 + 100 + 160, 25)
    window._result_mode_context = "rta"  # the team is only known after the draft
    assert stats_helpers.unit_final_stats_values(window, 2, [1, 2], gear)["ATK"] == 1100


def test_solver_knows_built_members_and_demanded_sets():
    account, store = _account(), BuildStore()
    req = GreedyRequest(mode="off_optimizer", unit_ids_in_order=[1, 2], unit_team_index={1: 0, 2: 0})
    built = GreedyUnitResult(1, True, "", runes_by_slot=_gear(1))
    assert _team_set_bonus(account, store, req, 2, [built]) == {"ATK": 160}
    assert _team_set_bonus(account, store, req, 2, []) == {}
    store.set_unit_builds("off_optimizer", 1, [Build(id="d", name="d", set_options=[["Violent", "Fight"]])])
    assert _team_set_bonus(account, store, req, 2, []) == {"ATK": 80}
    req.unit_team_index = {1: 0, 2: 1}  # another team
    assert _team_set_bonus(account, store, req, 2, [built]) == {}
