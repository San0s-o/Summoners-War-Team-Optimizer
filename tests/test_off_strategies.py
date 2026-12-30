"""Off optimizer strategies: which build settings count, and what the build dialog shows for them."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QWidget

from desktop_app.domain.models import AccountData, Artifact, Rune, Unit
from desktop_app.domain.presets import Build, BuildStore
from desktop_app.domain.skill_damage import SkillDamage
from desktop_app.engine import greedy_optimizer
from desktop_app.engine import off_optimizer as off
from desktop_app.engine.off_optimizer import (
    STRATEGY_BOOSTED_DAMAGE, STRATEGY_BRUISER, STRATEGY_FIRST_TURN, STRATEGY_FIRST_TURN_DAMAGE, STRATEGY_SECOND_TURN,
    OffOptimizerRequest,
    OpeningTurnEffect, fast_enough_speeds, strategy_roles,
)
from desktop_app.ui.dialogs.build_dialog import BuildDialog

MODE = "off_optimizer"
SUPPORT, DEALER = 1, 2  # DEALER: base ATK far above HP and DEF


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(greedy_optimizer, "_upload_cloud_build_preferences_for_request", lambda *_a: None)
    monkeypatch.setattr(greedy_optimizer, "_load_learned_rune_sets", lambda *_a: {})


def _account() -> AccountData:
    """Per slot and monster one fast rune (SPD) and one strong rune (ATK%, CD, HP%), no speed sets."""
    units = {
        SUPPORT: Unit(SUPPORT, 10001, 1, 40, 6, 700, 500, 700, 100, 15, 0, 15, 50),
        DEALER: Unit(DEALER, 10002, 1, 40, 6, 500, 900, 500, 95, 15, 0, 15, 50),
    }
    runes = []
    for slot in range(1, 7):
        for copy in range(2):
            main = (4, 63) if slot in (2, 4, 6) else {1: (3, 160), 3: (5, 160), 5: (1, 2448)}[slot]
            base = slot * 10 + copy * 2
            set_id = (1, 2, 4, 1, 2, 4)[slot - 1]
            runes.append(Rune(base, slot, set_id, 5, 6, 15, main, (0, 0), [(8, 30, 0, 0)], 0, 0, 5))
            runes.append(Rune(base + 1, slot, set_id, 5, 6, 15, main, (0, 0), [(10, 28, 0, 0), (4, 20, 0, 0), (2, 20, 0, 0)], 0, 0, 5))
    artifacts = [
        Artifact(100 + kind * 10 + n, 0, kind, kind, 0, 5, 15, 5, (101, 100), []) for kind in (1, 2) for n in range(2)
    ]
    return AccountData(units_by_id=units, runes=runes, artifacts=artifacts)


def _store(tmp_path, **builds) -> BuildStore:
    store = BuildStore()
    for name, fields in builds.items():
        store.set_unit_builds(MODE, {"support": SUPPORT, "dealer": DEALER}[name], [Build(id="d", name="d", **fields)])
    return store


def _speeds(strategy, store, order=(SUPPORT, DEALER), profile="gpu_combo", chosen=None, fill=False, dealer="attack"):
    req = OffOptimizerRequest(
        unit_ids=list(order), strategy=strategy, expected_opening_order=list(order), workers=2, time_limit_per_unit_s=2.0,
        quality_profile=profile, pass_count=3 if profile == "gpu_combo" else 1,
        unit_archetype_by_uid={SUPPORT: "Support", DEALER: dealer}, unit_role_by_uid=chosen or {},
        turn_effects_by_unit={SUPPORT: OpeningTurnEffect(atb_boost_pct=30.0)},  # opens, so it is built for speed
    )
    if fill:
        req.turn_effects_by_unit = {SUPPORT: OpeningTurnEffect(atb_boost_pct=100.0, single_target=True)}
    results = off.optimize_off_optimizer(_account(), store, req).optimization.results
    assert all(r.ok for r in results), [r.message for r in results]
    return {r.unit_id: r.final_speed for r in results}


@pytest.mark.parametrize("profile", ["gpu_combo", "max_quality"])
def test_second_turn_keeps_the_turn_order_also_for_a_filled_unit(tmp_path, profile):
    fast = _store(tmp_path, dealer={"stat_weights": {"SPD": 1.0, "ATK": 0.0, "CD": 0.0, "HP": 0.0}})
    speeds = _speeds(STRATEGY_SECOND_TURN, fast, profile=profile, fill=True)
    assert speeds[SUPPORT] > speeds[DEALER]


@pytest.mark.parametrize("profile", ["gpu_combo", "max_quality"])
def test_bruiser_supports_are_fast_and_the_others_are_not(tmp_path, profile):
    speeds = _speeds(STRATEGY_BRUISER, _store(tmp_path), order=(DEALER, SUPPORT), profile=profile, fill=True, dealer="HP")
    assert speeds[SUPPORT] > 200 and speeds[DEALER] < 130  # an HP type counts as damage dealer here
    swapped = _speeds(STRATEGY_BRUISER, _store(tmp_path), profile=profile, chosen={SUPPORT: "damage", DEALER: "support"})
    assert swapped[DEALER] > 200 and swapped[SUPPORT] < 130


def test_boosted_damage_keeps_the_dealer_on_damage_with_own_settings(tmp_path):
    plain = _speeds(STRATEGY_BOOSTED_DAMAGE, _store(tmp_path))
    own = _speeds(STRATEGY_BOOSTED_DAMAGE, _store(tmp_path, dealer={"mainstats": {4: ["ATK%"]}}))
    assert plain[SUPPORT] > 200 and plain[DEALER] == 95
    assert own == plain


def test_boosted_damage_dealer_in_front_does_not_slow_the_team_down(tmp_path):
    speeds = _speeds(STRATEGY_BOOSTED_DAMAGE, _store(tmp_path), order=(DEALER, SUPPORT))
    assert speeds[SUPPORT] > 200 and speeds[DEALER] == 95


def _moves_before_the_enemy(speeds, effects):
    return off._simulate_opening(list(speeds), speeds, effects, max(speeds.values()))[-1].unit_id == off.ENEMY


def test_speed_after_the_boost_is_the_lowest_that_still_moves_before_the_enemy():
    boost = {1: OpeningTurnEffect(atb_boost_pct=30.0)}
    needed = fast_enough_speeds([1, 2, 3], {1: 300}, boost)
    assert _moves_before_the_enemy({1: 300, **needed}, boost)
    for uid in (2, 3):
        assert not _moves_before_the_enemy({1: 300, **needed, uid: needed[uid] - 1}, boost)
    assert fast_enough_speeds([1, 2, 3], {1: 300}, {}) == {}  # nothing pulls the team past an equally fast enemy
    only_2 = {1: OpeningTurnEffect(atb_boost_pct=30.0, single_target=True, target_uid=2)}
    assert list(fast_enough_speeds([1, 2, 3], {1: 300}, only_2)) == [2]


def _first_turn_damage(account, profile="gpu_combo", effects=None, chosen=None, enemy_spd=0):
    # The dealer leads the deck, but whoever boosts has to move first.
    req = OffOptimizerRequest(
        unit_ids=[DEALER, SUPPORT], strategy=STRATEGY_FIRST_TURN_DAMAGE, expected_opening_order=[DEALER, SUPPORT],
        workers=2, time_limit_per_unit_s=2.0, quality_profile=profile, pass_count=1,
        turn_effects_by_unit={SUPPORT: OpeningTurnEffect(atb_boost_pct=30.0)} if effects is None else effects,
        unit_role_by_uid=chosen or {}, enemy_spd=enemy_spd,
    )
    result = off.optimize_off_optimizer(account, BuildStore(), req)
    assert all(r.ok for r in result.optimization.results), [r.message for r in result.optimization.results]
    return result, {r.unit_id: r.final_speed for r in result.optimization.results}


@pytest.mark.parametrize("profile", ["gpu_combo", "max_quality"])
def test_first_turn_damage_gives_the_dealer_just_enough_speed(profile):
    result, speeds = _first_turn_damage(_account(), profile)
    assert result.ok and speeds[SUPPORT] == 280  # every fast rune
    needed = fast_enough_speeds([SUPPORT, DEALER], {SUPPORT: 280}, {SUPPORT: OpeningTurnEffect(atb_boost_pct=30.0)})[DEALER]
    assert needed <= speeds[DEALER] < needed + 30  # one fast rune less would be too slow
    result, relaxed = _first_turn_damage(_account(), profile, enemy_spd=200)
    assert result.ok and relaxed[SUPPORT] == 280 and relaxed[DEALER] < speeds[DEALER]  # a slow enemy leaves more damage
    result, _speeds = _first_turn_damage(_account(), profile, enemy_spd=300)
    assert not result.ok and result.opening.missing[SUPPORT] == 20


@pytest.mark.parametrize("profile", ["gpu_combo", "max_quality"])
def test_chosen_roles_decide_who_races(profile):
    _result, speeds = _first_turn_damage(_account(), profile, chosen={DEALER: "opener", SUPPORT: "damage"})
    assert speeds[DEALER] == 275 and speeds[SUPPORT] < speeds[DEALER]  # every fast rune
    result, speeds = _first_turn_damage(_account(), profile, chosen={DEALER: "damage", SUPPORT: "damage"})
    assert not result.ok and speeds == {DEALER: 125, SUPPORT: 100}  # nobody races, only the turn order holds


def test_a_support_behind_the_dealer_does_not_push_its_speed_up():
    account = _account()
    account.units_by_id[3] = replace(account.units_by_id[SUPPORT], unit_id=3)
    account.runes += [replace(r, rune_id=r.rune_id + 100) for r in account.runes]
    account.artifacts += [replace(a, artifact_id=a.artifact_id + 100) for a in account.artifacts]
    req = OffOptimizerRequest(
        unit_ids=[SUPPORT, DEALER, 3], strategy=STRATEGY_FIRST_TURN_DAMAGE, workers=2, time_limit_per_unit_s=2.0, pass_count=1,
        turn_effects_by_unit={SUPPORT: OpeningTurnEffect(atb_boost_pct=70.0)},
    )
    store = BuildStore()
    store.set_unit_builds(MODE, 3, [Build(id="d", name="d", stat_weights={"SPD": 1.0})])  # would take every fast rune
    result = off.optimize_off_optimizer(account, store, req)
    # Both need 156; a fast rune is worth 30: 95 + 3 * 30 for the dealer, 100 + 2 * 30 for the support behind it.
    assert result.ok and {r.unit_id: r.final_speed for r in result.optimization.results} == {SUPPORT: 280, DEALER: 185, 3: 160}


@pytest.mark.parametrize("profile", ["gpu_combo", "max_quality"])
def test_first_turn_damage_still_builds_a_team_that_cannot_be_fast_enough(profile):
    account = _account()
    account.runes = [r for r in account.runes if r.sec_eff[0][0] != 8 or r.rune_id % 10 == 0]  # one fast rune per slot
    result, speeds = _first_turn_damage(account, profile)
    assert not result.ok and speeds == {SUPPORT: 280, DEALER: 95}
    result, speeds = _first_turn_damage(_account(), profile, effects={})  # no boost: the first in the order races
    assert not result.ok and speeds[DEALER] > speeds[SUPPORT]


def test_an_unreachable_enemy_gets_the_fastest_team_and_the_real_gap():
    req = OffOptimizerRequest(
        unit_ids=[SUPPORT, DEALER], strategy=off.STRATEGY_FIRST_TURN, workers=2, time_limit_per_unit_s=2.0, pass_count=3, enemy_spd=400,
        turn_effects_by_unit={SUPPORT: OpeningTurnEffect(atb_boost_pct=30.0)},
    )
    result = off.optimize_off_optimizer(_account(), BuildStore(), req)
    assert not result.ok and all(r.ok for r in result.optimization.results)
    assert result.opening.missing[SUPPORT] == 400 - 280  # with every fast rune


@pytest.mark.parametrize("profile", ["gpu_combo", "max_quality"])
def test_stat_sliders_count_in_every_quality_profile(tmp_path, profile):
    assert _speeds(STRATEGY_SECOND_TURN, _store(tmp_path), profile=profile)[SUPPORT] == 100
    fast = _store(tmp_path, support={"stat_weights": {"SPD": 1.0, "HP": 0.5}})
    assert _speeds(STRATEGY_SECOND_TURN, fast, profile=profile)[SUPPORT] == 280


@pytest.mark.parametrize("profile", ["gpu_combo", "max_quality"])
def test_attack_lead_shifts_the_dealer_from_attack_to_crit_damage(tmp_path, profile):
    account = _account()
    account.units_by_id[DEALER] = replace(account.units_by_id[DEALER], crit_rate=100, crit_dmg=100)
    fast = [r for r in account.runes if r.sec_eff[0][0] == 8]  # for the support
    plain = [Rune(200 + s, s, (1, 2, 4, 1, 2, 4)[s - 1], 5, 6, 15, (2, 10), (0, 0), [], 0, 0, 5) for s in (1, 2, 3, 5, 6)]
    choice = [Rune(300 + stat, 4, 1, 5, 6, 15, (stat, value), (0, 0), [], 0, 0, 5) for stat, value in ((4, 63), (10, 60))]
    account.runes = fast + plain + choice
    account.artifacts = [replace(art, pri_effect=(100, 1500)) for art in account.artifacts]

    def slot_4(lead):
        req = OffOptimizerRequest(
            unit_ids=[SUPPORT, DEALER], strategy=STRATEGY_BOOSTED_DAMAGE, expected_opening_order=[SUPPORT, DEALER],
            workers=2, time_limit_per_unit_s=2.0, quality_profile=profile, pass_count=1,
            turn_effects_by_unit={SUPPORT: OpeningTurnEffect(atb_boost_pct=30.0)}, unit_leader_stat_bonus=lead,
        )
        results = off.optimize_off_optimizer(account, _store(tmp_path), req).optimization.results
        return account.runes_by_id()[next(r for r in results if r.unit_id == DEALER).runes_by_slot[4]].pri_eff[0]

    assert slot_4({}) == 4
    assert slot_4({DEALER: {"ATK": 1800}}) == 10  # far more than any real lead, so one rune is enough to see it


def test_second_turn_ignores_ticks_and_does_not_race_with_swift(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(off, "optimize_greedy", lambda _a, presets, req: seen.append((presets, req))
                        or greedy_optimizer.GreedyResult(True, "ok", []))
    store = _store(tmp_path, support={"spd_tick": 5, "set_options": [["Swift"]], "stat_weights": {"ACC": 1.0}})
    for strategy in (STRATEGY_SECOND_TURN, STRATEGY_FIRST_TURN):
        off.optimize_off_optimizer(_account(), store, OffOptimizerRequest(unit_ids=[SUPPORT, DEALER], strategy=strategy))
    (second, second_req), (first, first_req) = seen[:2]
    [used] = second.get_unit_builds(MODE, SUPPORT)
    assert (used.spd_tick, used.set_options, used.stat_weights) == (0, [["Swift"]], {"ACC": 1.0})
    assert first.get_unit_builds(MODE, SUPPORT)[0].spd_tick == 5
    assert store.get_unit_builds(MODE, SUPPORT)[0].spd_tick == 5  # still saved
    swift = [Build(id="d", name="d", set_options=[["Swift"]])]
    assert not greedy_optimizer._force_swift_speed_priority(second_req, SUPPORT, swift)
    assert greedy_optimizer._force_swift_speed_priority(first_req, SUPPORT, swift)


def test_own_weights_change_the_strategy_weights_one_by_one():
    weights = greedy_optimizer._stat_multipliers_for(
        [Build(id="d", name="d", stat_weights={"ACC": 1.0, "HP": 0.5})], {"HP": 1.0, "DEF": 1.0})
    assert weights == {12: 2.0, 5: 2.0, 6: 2.0}  # ACC added, HP back to normal, DEF still doubled


def _role_names(strategy, effects=None, chosen=None):
    req = OffOptimizerRequest(
        unit_ids=[SUPPORT, DEALER], strategy=strategy, turn_effects_by_unit=effects or {}, unit_role_by_uid=chosen or {})
    return {uid: (r.name, r.uses_weights, r.uses_tick) for uid, r in strategy_roles(_account(), req, [SUPPORT, DEALER]).items()}


def test_roles_say_what_counts():
    fill = {SUPPORT: OpeningTurnEffect(atb_boost_pct=100.0, single_target=True)}
    boost = {DEALER: OpeningTurnEffect(atb_boost_pct=30.0)}
    assert _role_names(STRATEGY_FIRST_TURN) == {SUPPORT: ("speed", True, True), DEALER: ("speed", True, True)}
    assert _role_names(STRATEGY_FIRST_TURN, fill)[DEALER] == ("filled", True, True)
    assert _role_names(STRATEGY_BOOSTED_DAMAGE) == {SUPPORT: ("speed", True, True), DEALER: ("damage", False, False)}
    assert _role_names(STRATEGY_BOOSTED_DAMAGE, boost)[DEALER] == ("opener", True, True)  # opens, so it needs speed
    assert _role_names(STRATEGY_FIRST_TURN_DAMAGE) == {
        SUPPORT: ("opener", True, True), DEALER: ("fast_enough_damage", False, False)}
    assert _role_names(STRATEGY_FIRST_TURN_DAMAGE, boost) == {
        SUPPORT: ("support", True, False), DEALER: ("opener", True, True)}
    assert _role_names(STRATEGY_FIRST_TURN_DAMAGE, fill)[DEALER][0] == "damage"  # moves on the fill
    # The user's choice beats boosts and monster types, where the strategy offers it.
    swapped = {SUPPORT: "damage", DEALER: "opener"}
    assert [r[0] for r in _role_names(STRATEGY_FIRST_TURN_DAMAGE, {SUPPORT: boost[DEALER]}, swapped).values()] == [
        "fast_enough_damage", "opener"]
    assert [r[0] for r in _role_names(STRATEGY_BOOSTED_DAMAGE, {}, swapped).values()] == ["damage", "opener"]
    assert _role_names(STRATEGY_FIRST_TURN_DAMAGE, {}, {DEALER: "support"})[DEALER][0] == "support"
    assert _role_names(STRATEGY_BOOSTED_DAMAGE, {}, {DEALER: "support"})[DEALER][0] == "damage"  # not offered: automatic
    assert _role_names(STRATEGY_FIRST_TURN, {}, swapped)[SUPPORT][0] == "speed"
    assert _role_names(STRATEGY_BRUISER, boost) == {SUPPORT: ("tank_fast", True, False), DEALER: ("tank_damage", True, False)}
    assert _role_names(STRATEGY_BRUISER, {}, {DEALER: "support"})[DEALER][0] == "tank_fast"
    assert _role_names(STRATEGY_SECOND_TURN) == {SUPPORT: ("survival", True, False), DEALER: ("damage", True, False)}


@pytest.fixture
def dialog(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    parent, account, opened = QWidget(), _account(), []

    def make(strategy, store, chosen=None, skills=None):
        units = [(SUPPORT, "Support"), (DEALER, "Dealer")]

        def roles(order, effects, choices, slots):
            fx = {u: OpeningTurnEffect(float(c["atb_boost_pct"])) for u, c in effects.items() if c.get("atb_boost_pct")}
            return strategy_roles(account, OffOptimizerRequest(
                unit_ids=order, strategy=strategy, turn_effects_by_unit=fx, unit_role_by_uid=choices,
                unit_damage_skill_by_uid={uid: SkillDamage(expression="ATK" if slot != 3 else "DEF") for uid, slot in slots.items()},
            ), order)

        second = strategy == STRATEGY_SECOND_TURN
        opened.append(BuildDialog(
            parent, "Builds", units, store, MODE, account, lambda _uid: QIcon(), order_teams=[units],
            show_turn_effect_controls=not second, leaders=[DEALER], lead_texts={SUPPORT: "HP +33%", DEALER: ""},
            order_turn_effect_capabilities={DEALER: {"has_atb_boost": True, "max_atb_boost_pct": 30}},
            strategy=strategy, roles_fn=roles, role_options=off.ROLE_CHOICES.get(strategy, ()), role_choices=chosen,
            skill_options={DEALER: [(1, "S1 · ATK"), (3, "S3 · DEF")], SUPPORT: []}, skill_choices=skills,
        ))
        opened[-1]._ensure_all_editor_pages()
        app.processEvents()
        return opened[-1]

    yield make
    for dlg in opened:
        dlg.reject()


def _shown(dlg, uid):
    editor = dlg._unit_editors[uid]
    return not editor._tick_box.isHidden(), not editor.refs.wt_hp.isHidden()


def test_dialog_hides_what_the_strategy_ignores(dialog, tmp_path):
    dlg = dialog(STRATEGY_BOOSTED_DAMAGE, _store(tmp_path))
    assert _shown(dlg, SUPPORT) == (True, True) and _shown(dlg, DEALER) == (False, False)
    # The dealer gets an ATB boost: it opens now, so speed settings are back.
    dlg._order_section._team_effect_controls[(0, DEALER)][1].setChecked(True)
    assert _shown(dlg, DEALER) == (True, True)
    assert _shown(dialog(STRATEGY_SECOND_TURN, _store(tmp_path)), SUPPORT) == (False, True)
    tuned = dialog(STRATEGY_FIRST_TURN_DAMAGE, _store(tmp_path))
    assert _shown(tuned, SUPPORT) == (True, True) and _shown(tuned, DEALER) == (False, False)


def test_role_can_be_chosen_per_monster(dialog, tmp_path):
    dlg = dialog(STRATEGY_FIRST_TURN_DAMAGE, _store(tmp_path), {DEALER: "opener"})
    assert dlg.team_order_by_lists() == [[DEALER, SUPPORT]]  # races, so it moves first
    combo = dlg._role_combos[DEALER]
    assert combo.currentData() == "opener" and not combo.isHidden() and _shown(dlg, DEALER) == (True, True)
    combo.setCurrentIndex(combo.findData("damage"))
    dlg._role_combos[SUPPORT].setCurrentIndex(combo.findData("opener"))
    assert dlg.team_order_by_lists() == [[SUPPORT, DEALER]] and _shown(dlg, DEALER) == (False, False)
    assert dlg.role_choices() == {SUPPORT: "opener", DEALER: "damage"}
    dlg._on_restore_saved_preset()
    assert dlg.role_choices() == {SUPPORT: "", DEALER: "opener"} and dlg.team_order_by_lists() == [[DEALER, SUPPORT]]
    bruiser = dialog(STRATEGY_BRUISER, _store(tmp_path), {SUPPORT: "damage", DEALER: "support"})
    assert bruiser.team_order_by_lists() == [[DEALER, SUPPORT]] and _shown(bruiser, DEALER) == (False, True)
    # Boosted Damage has no supports: automatic there, but the choice stays saved. Other strategies offer nothing.
    boosted = dialog(STRATEGY_BOOSTED_DAMAGE, _store(tmp_path), {DEALER: "support"})
    assert boosted._role_combos[DEALER].currentData() == "" and boosted.role_choices()[DEALER] == "support"
    assert boosted.team_order_by_lists() == [[SUPPORT, DEALER]]
    boosted._role_combos[DEALER].setCurrentIndex(1)
    assert boosted.role_choices()[DEALER] == "opener" and boosted.team_order_by_lists() == [[DEALER, SUPPORT]]
    assert dialog(STRATEGY_FIRST_TURN, _store(tmp_path), {DEALER: "damage"}).role_choices() == {}


def test_damage_skill_can_be_chosen_and_moves_the_priorities(dialog, tmp_path):
    dlg = dialog(STRATEGY_SECOND_TURN, _store(tmp_path), skills={DEALER: 1})
    combo, editor = dlg._skill_combos[DEALER], dlg._unit_editors[DEALER]
    assert list(dlg._skill_combos) == [DEALER] and combo.currentData() == 1 and not editor._skill_box.isHidden()
    assert (editor.refs.wt_atk.value(), editor.refs.wt_def.value()) == (10, 5)
    combo.setCurrentIndex(combo.findData(3))
    assert (editor.refs.wt_atk.value(), editor.refs.wt_def.value()) == (0, 10)
    assert dlg.skill_choices() == {DEALER: 3}
    assert dlg._read_stat_weights_from_editor(DEALER) == {}  # the strategy's start, not the user's own choice
    editor.refs.wt_def.setValue(7)
    combo.setCurrentIndex(0)
    assert editor.refs.wt_def.value() == 7 and dlg._read_stat_weights_from_editor(DEALER) == {"DEF": 0.7}
    bruiser = dialog(STRATEGY_BRUISER, _store(tmp_path), {DEALER: "support"})
    assert bruiser._unit_editors[DEALER]._skill_box.isHidden()  # not built for damage


def test_leader_can_be_chosen_in_every_strategy(dialog, tmp_path):
    for strategy in (STRATEGY_BOOSTED_DAMAGE, STRATEGY_SECOND_TURN):
        dlg = dialog(strategy, _store(tmp_path))
        combo, pill = dlg._order_section._lead_combo_by_team[0], dlg._order_section._boxes[0].pill
        assert combo.count() == 2 and "HP +33%" in combo.itemText(0)
        assert dlg.team_leaders_by_lists() == [DEALER] and not pill.isHidden()  # the dealer's skill does nothing here
        combo.setCurrentIndex(0)
        assert dlg.team_leaders_by_lists() == [SUPPORT] and pill.isHidden()


def test_hidden_settings_stay_saved_and_strategy_weights_are_the_starting_point(dialog, tmp_path):
    store = _store(tmp_path, support={"spd_tick": 5, "turn_order": 1, "stat_weights": {"ACC": 0.8}},
                   dealer={"spd_tick": 3, "turn_order": 2})  # as a race this order would be rejected
    dlg = dialog(STRATEGY_SECOND_TURN, store)
    refs = dlg._unit_editors[SUPPORT].refs
    assert [refs.wt_hp.value(), refs.wt_def.value(), refs.wt_atk.value(), refs.wt_acc.value()] == [10, 10, 5, 8]
    refs.wt_hp.setValue(5)  # back to normal although the strategy doubles it
    dlg.apply_to_store()
    saved = store.get_unit_builds(MODE, SUPPORT)[0]
    assert saved.stat_weights == {"HP": 0.5, "ACC": 0.8} and saved.spd_tick == 5
    assert store.get_unit_builds(MODE, DEALER)[0].stat_weights == {}

    # First Turn starts from neutral sliders and keeps the choice made for Second Turn.
    first = dialog(STRATEGY_FIRST_TURN, store)
    assert first._unit_editors[SUPPORT].refs.wt_def.value() == 5
    assert first._read_stat_weights_from_editor(SUPPORT) == {"HP": 0.5, "ACC": 0.8}
