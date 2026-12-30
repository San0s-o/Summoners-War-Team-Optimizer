"""The team's first round against the fastest enemy: up to which SPD it works, who is too slow, building for it.

Without a given speed the enemy is a mirror: as fast as the own fastest monster."""
import random

import pytest

from desktop_app.domain.models import AccountData
from desktop_app.domain.presets import BuildStore
from desktop_app.engine import off_optimizer as off
from desktop_app.engine.greedy_optimizer import GreedyResult, GreedyUnitResult
from desktop_app.engine.off_optimizer import (
    ENEMY, STRATEGY_BOOSTED_DAMAGE, STRATEGY_FIRST_TURN, OffOptimizerRequest, OpeningTurnEffect, check_opening,
)
from desktop_app.i18n import de, en

PUSH = OpeningTurnEffect(atb_boost_pct=30.0, applies_spd_buff=True)


def _results(speeds):
    return [GreedyUnitResult(uid, True, "ok", {}, final_speed=spd) for uid, spd in speeds.items()]


def _check(speeds, effects=None, enemy_spd=0):
    return check_opening(list(speeds), _results(speeds), effects or {}, {}, enemy_spd)


def _all_first(speeds, effects, enemy):
    return off._simulate_opening(list(speeds), speeds, effects, enemy)[-1].unit_id == ENEMY


def test_turns_follow_ticks_and_the_team_wins_a_tie():
    turns = off._simulate_opening([1], {1: 300}, {}, 300)
    assert [(t.unit_id, t.tick) for t in turns] == [(1, 5), (ENEMY, 6)]
    assert turns[0].atb_pct == pytest.approx(105.0)
    assert [t.unit_id for t in off._simulate_opening([1], {1: 300}, {}, 301)] == [ENEMY, 1]


def test_safe_speed_is_the_highest_enemy_the_team_beats():
    rng = random.Random(1)
    for _ in range(200):
        speeds = {uid: rng.randint(120, 330) for uid in (1, 2, 3)}
        effects = {1: rng.choice([PUSH, OpeningTurnEffect(atb_boost_pct=20.0), OpeningTurnEffect()])}
        safe = _check(speeds, effects).safe_spd
        beaten = [enemy for enemy in range(1, 400) if _all_first(speeds, effects, enemy)]
        assert beaten == list(range(1, safe + 1)), (speeds, effects)


def test_a_boost_pulls_the_team_past_faster_enemies():
    speeds = {1: 300, 2: 240, 3: 240}
    plain, boosted = _check(speeds), _check(speeds, {1: PUSH})
    assert plain.safe_spd < 260 and plain.next_uid == 2
    assert boosted.safe_spd > plain.safe_spd + 30


def test_too_slow_units_are_named_with_just_enough_speed():
    speeds, enemy = {1: 300, 2: 180, 3: 120}, 290
    check = _check(speeds, {1: PUSH}, enemy)  # 3 gets fast enough to move before 2, which then needs more again
    assert not check.ok and list(check.missing) == [2, 3]
    assert check.missing == {uid: check.needed_speeds[uid] - speeds[uid] for uid in check.missing}
    fixed = {**speeds, **check.needed_speeds}
    assert _all_first(fixed, {1: PUSH}, enemy)
    for uid in check.needed_speeds:
        assert not _all_first({**fixed, uid: fixed[uid] - 1}, {1: PUSH}, enemy)


def test_without_a_given_speed_the_enemy_is_as_fast_as_the_own_fastest():
    lost, won = _check({1: 300, 2: 180}, {1: PUSH}), _check({1: 300, 2: 240}, {1: PUSH})
    assert not lost.ok and (lost.enemy_spd, lost.mirror_spd, list(lost.missing)) == (300, 300, [2])
    assert won.ok and won.safe_spd >= 300 and not won.missing
    asked = _check({1: 300, 2: 240}, {1: PUSH}, 200)
    assert asked.ok and (asked.enemy_spd, asked.mirror_spd) == (200, 300)


def test_a_fill_goes_to_its_target_or_the_next_ally():
    speeds = {1: 300, 2: 200, 3: 150}

    def order(target, more=None):
        fill = OpeningTurnEffect(atb_boost_pct=100.0, single_target=True, target_uid=target)
        return [t.unit_id for t in off._simulate_opening(list(speeds), speeds, {1: fill, **(more or {})}, 299)]

    assert order(3)[:2] == [1, 3] and order(0)[:2] == [1, 2]


def _optimize(monkeypatch, attempts, **request):
    """Runs the off optimizer on canned solver results; returns its result and the requests it sent."""
    seen = []
    monkeypatch.setattr(off, "optimize_greedy",
                        lambda _a, _p, req: seen.append(req) or GreedyResult(True, "ok", _results(attempts[len(seen) - 1])))
    return off.optimize_off_optimizer(AccountData(), BuildStore(), OffOptimizerRequest(unit_ids=[1, 2], **request)), seen


def test_the_optimizer_builds_for_the_enemy_speed(monkeypatch):
    slow, fast = {1: 300, 2: 200}, {1: 300, 2: 285}
    result, seen = _optimize(monkeypatch, [slow, fast], strategy=STRATEGY_FIRST_TURN, enemy_spd=280)
    assert result.ok and result.opening.safe_spd >= 280 and len(seen) == 2
    floor = seen[1].unit_min_final_speed[2]
    assert list(seen[1].unit_min_final_speed) == [2] and 270 <= floor <= 280
    assert floor < seen[1].unit_max_final_speed[2] < floor + 10  # no more speed than it needs


def test_the_mirror_is_built_for_without_slowing_the_opener_down(monkeypatch):
    boost = {1: PUSH}
    result, seen = _optimize(monkeypatch, [{1: 300, 2: 180}, {1: 300, 2: 240}], strategy=STRATEGY_FIRST_TURN, turn_effects_by_unit=boost)
    assert result.ok and result.opening.safe_spd >= 300 and list(seen[1].unit_min_final_speed) == [2]
    assert seen[1].unit_solve_rank is None and seen[1].unit_max_final_speed is None  # the opener still picks first


def test_boosted_damage_gives_up_damage_only_to_win_the_opening(monkeypatch):
    slow, still_slow = {1: 300, 2: 200}, {1: 300, 2: 220}
    result, seen = _optimize(monkeypatch, [slow, still_slow], strategy=STRATEGY_BOOSTED_DAMAGE)
    assert result.ok and not result.opening.ok and result.opening.missing  # losing to a mirror is accepted here
    result, seen = _optimize(monkeypatch, [slow, still_slow], strategy=STRATEGY_BOOSTED_DAMAGE, enemy_spd=280)
    assert not result.ok and len(seen) == 2
    assert {r.unit_id: r.final_speed for r in result.optimization.results} == slow


def test_texts_exist():
    for key in ("off.moves_first", "off.mirror_ok", "off.mirror_cut", "off.mirror_accepted", "off.too_slow", "off.lacks_spd", "off.enemy", "off.label_enemy_spd", "off.enemy_spd_tip"):
        assert key in de.STRINGS and key in en.STRINGS
