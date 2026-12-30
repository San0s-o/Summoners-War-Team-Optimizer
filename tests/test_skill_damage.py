"""Damage from skill formulas: what may be evaluated, which skill counts, and what the solvers make of it."""
from types import SimpleNamespace

import pytest

from desktop_app.domain.models import AccountData, Artifact, Rune, Unit
from desktop_app.domain.presets import BuildStore
from desktop_app.domain.skill_damage import ATK_SKILL, SkillDamage, main_skill, parse_formula, skills_to_choose
from desktop_app.engine import greedy_optimizer as g
from desktop_app.engine import off_optimizer as off

STATS = {"HP": 20000, "ATK": 2000, "DEF": 1000, "SPD": 200, "CR": 100, "CD": 200}


def _db(*skills):
    """Skills as (id, slot, hits, formula, description, upgrade lines)."""
    return SimpleNamespace(
        skill_formulas={s[0]: (s[2], s[3]) for s in skills}, skill_slots={s[0]: s[1] for s in skills},
        skill_descriptions={s[0]: s[4] for s in skills}, skill_upgrade_lines={s[0]: tuple(s[5]) for s in skills},
    )


def _unit(uid=1, *skills):
    return Unit(uid, 10000 + uid, 1, 40, 6, 700, 700, 700, 100, 15, 0, 15, 50, skills=skills)


@pytest.mark.parametrize("formula, expected", [
    ("3.0*{ATK} + 3.0*{DEF}", 9000),
    ("{ATK}*({SPD} + 90)/70", 2000 * 290 / 70),
    ("0.2*{MAX HP} (Fixed)", 4000),
    ("0.06*{Target MAX HP} + 1.0*{ATK}", 3800),
    ("{ATK}*(14.0 - 10.0*{Target Current HP %})", 8000),
])
def test_formula_gives_the_damage_of_one_hit(formula, expected):
    assert SkillDamage(expression=parse_formula(formula), fixed=True).amount(STATS) == pytest.approx(expected)


@pytest.mark.parametrize("formula", [
    "", "2.5*ATK_ALL_OURSIDE", "{ATK}*(10.3*0.85**(0.01*TARGET_{DEF}) + 4.8)", "9**9**9*{ATK}", "__import__('os')", "ATK.real",
    "3000.0", "{ATK}/0", "{ATK}*(", "0.3*{Target MAX HP}",
])
def test_formula_that_cannot_be_used_is_dropped(formula):
    assert parse_formula(formula) == ""


def test_skill_ups_add_to_crit_damage_and_crit_rate_stops_at_100():
    skill = SkillDamage(skill_ups=0.3)
    assert skill.amount(STATS) == pytest.approx(2000 * (1 + 0.3 + 2.0))
    assert skill.amount({**STATS, "CR": 130}) == skill.amount(STATS)


def test_strongest_skill_counts_with_the_levels_the_monster_has():
    db = _db((11, 1, 1, "3.6*{ATK}", "Attacks.", []),
             (13, 3, 3, "0.68*{ATK}", "Hits 3 times, ignoring their Defense.", ["Damage +10%", "Cooltime Turn -1", "Damage +20%"]),
             (12, 2, 0, "9.0*{ATK}", "Heals.", []))
    best = main_skill(_unit(1, (11, 1), (12, 1), (13, 3)), db)
    assert (best.slot, best.skill_ups, best.ignores_def) == (3, 0.1, True)
    assert main_skill(_unit(1, (11, 1), (13, 3)), db, slot=1).slot == 1
    assert main_skill(_unit(1, (99, 1)), db) is ATK_SKILL  # catalog without formulas: ATK as before


def test_choice_is_only_offered_when_skills_want_different_stats():
    db = _db((11, 1, 1, "3.6*{ATK}", "", []), (12, 2, 1, "5.0*{ATK}", "", []), (13, 3, 1, "3.0*{ATK} + 3.0*{DEF}", "", []))
    assert skills_to_choose(_unit(1, (11, 1), (12, 1)), db) == []
    assert [s.slot for s in skills_to_choose(_unit(1, (13, 1), (11, 1)), db)] == [1, 3]


def _account():
    """Per even slot one rune each with ATK%, DEF%, HP% and one SPD rune in slot 2; everything else equal."""
    runes = []
    for slot in range(1, 7):
        mains = [(4, 63), (6, 63), (2, 63)] if slot % 2 == 0 else [{1: (3, 160), 3: (5, 160), 5: (1, 2448)}[slot]] * 3
        for n, main in enumerate(mains + ([(8, 42)] if slot == 2 else [])):
            runes.append(Rune(slot * 10 + n, slot, 13 + n, 5, 6, 15, main, (0, 0), [(9, 20, 0, 0)], 0, 0, 5))
    artifacts = [Artifact(100 * kind + n, 0, kind, kind, 0, 5, 15, 5, (main, 1500 if main == 100 else 100), [])
                 for kind in (1, 2) for n, main in enumerate((100, 101, 102))]
    return AccountData(units_by_id={1: _unit(1)}, runes=runes, artifacts=artifacts)


@pytest.mark.parametrize("profile", ["gpu_combo", "max_quality"])
@pytest.mark.parametrize("expression, main, artifact", [("ATK", 4, 101), ("5 * DEF", 6, 102), ("0.3 * HP", 2, 100)])
def test_damage_dealer_gets_the_stat_the_skill_scales_with(monkeypatch, profile, expression, main, artifact):
    monkeypatch.setattr(g, "_upload_cloud_build_preferences_for_request", lambda *_a: None)
    monkeypatch.setattr(g, "_load_learned_rune_sets", lambda *_a: {})
    account = _account()
    result = off.optimize_off_optimizer(account, BuildStore(), off.OffOptimizerRequest(
        unit_ids=[1], strategy=off.STRATEGY_BOOSTED_DAMAGE, expected_opening_order=[1], unit_role_by_uid={1: "damage"},
        unit_damage_skill_by_uid={1: SkillDamage(expression=expression)}, quality_profile=profile, workers=2, time_limit_per_unit_s=2.0,
    )).optimization.results[0]
    runes, artifacts = account.runes_by_id(), {a.artifact_id: a for a in account.artifacts}
    assert [runes[result.runes_by_slot[slot]].pri_eff[0] for slot in (2, 4, 6)] == [main] * 3
    assert [artifacts[a].pri_effect[0] for a in result.artifacts_by_type.values()] == [artifact] * 2


def test_long_fights_favour_the_stat_the_skill_scales_with():
    account = _account()

    def weights(strategy, skill):
        req = off.OffOptimizerRequest(unit_ids=[1], strategy=strategy, unit_archetype_by_uid={1: "Attack"}, unit_damage_skill_by_uid=skill)
        return off.strategy_build_focus(account, req, [1])[0][1]

    assert weights(off.STRATEGY_SECOND_TURN, {}) == off.DAMAGE_STAT_WEIGHTS
    assert weights(off.STRATEGY_BRUISER, {}) == off.DAMAGE_TANK_STAT_WEIGHTS
    assert weights(off.STRATEGY_SECOND_TURN, {1: SkillDamage(expression="5 * DEF")}) == {"ATK": 0.0, "DEF": 1.0, "CR": 1.0, "CD": 1.0}
    assert weights(off.STRATEGY_BRUISER, {1: SkillDamage(expression="ATK * SPD")})["SPD"] == 1.0
