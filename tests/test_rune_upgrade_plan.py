from desktop_app.domain.models import Rune
from desktop_app.engine.efficiency import SubUpgrade, rune_efficiency, rune_efficiency_max, rune_upgrade_plan
from desktop_app import i18n
from desktop_app.i18n import de
from desktop_app.ui.rune_optimization_widget import _build_row

HP_FLAT, HP, ATK, DEF_FLAT, DEF, SPD, CR, CD, RES, ACC = 1, 2, 4, 5, 6, 8, 9, 10, 11, 12


def _rune(*subs, rune_class=5, slot=2, main=(SPD, 42), set_id=13):
    return Rune(rune_id=1, slot_no=slot, set_id=set_id, rank=5, rune_class=rune_class, upgrade_curr=15, pri_eff=main,
                prefix_eff=(0, 0), sec_eff=list(subs), occupied_type=0, occupied_id=0)


def _apply(rune, plan):
    """The rune after following the plan: a gem replaces the rolled value and its old grind."""
    subs = [
        (up.stat or eff, up.gem, 1, up.grind) if up.gem else (eff, val, gem, up.grind or grind)
        for (eff, val, gem, grind), up in zip(rune.sec_eff, plan)
    ]
    return _rune(*subs, rune_class=rune.rune_class)


def test_plan_names_missing_grinds_and_the_one_best_gem():
    rune = _rune((SPD, 20, 0, 3), (ATK, 14, 0, 10), (HP, 5, 0, 7), (CR, 12, 0, 0))
    assert rune_upgrade_plan(rune, "legend") == [
        SubUpgrade(grind=5),          # +3 can still become +5
        SubUpgrade(),                 # already fully ground
        SubUpgrade(gem=13, grind=10),  # the weak roll gets the gem, which also resets its grind
        SubUpgrade(),                 # crit rate can't be ground, and the gem is spent
    ]


def test_an_enchanted_rune_only_gets_grinds():
    rune = _rune((SPD, 20, 0, 0), (ACC, 4, 0, 0), (HP, 11, 1, 0))
    assert rune_upgrade_plan(rune, "hero") == [SubUpgrade(grind=4), SubUpgrade(), SubUpgrade(grind=7)]


def test_hero_plan_keeps_a_better_legend_grind():
    assert rune_upgrade_plan(_rune((SPD, 24, 0, 5)), "hero") == [SubUpgrade()]


def test_following_the_plan_reaches_exactly_the_shown_max():
    for rune_class in (5, 15):  # normal and ancient caps
        rune = _rune((SPD, 9, 0, 0), (ATK, 14, 0, 4), (HP, 5, 0, 7), (CR, 4, 0, 0), rune_class=rune_class)
        for tier in ("hero", "legend"):
            done = _apply(rune, rune_upgrade_plan(rune, tier))
            assert rune_efficiency(done) == rune_efficiency_max(rune, tier) > rune_efficiency(rune)


def test_card_row_shows_the_plan_per_tier(monkeypatch):
    monkeypatch.setitem(i18n._translations, "de", de.STRINGS)
    row = _build_row(_rune((SPD, 20, 0, 3), (CR, 4, 0, 0), (CD, 20, 0, 0)), "")
    assert [sub.plan["legend"] for sub in row.subs] == ["Grind +5", "Gem 9%", ""]
    assert [sub.plan["hero"] for sub in row.subs] == ["Grind +4", "Gem 7%", ""]
    row = _build_row(_rune((SPD, 4, 0, 3)), "")
    assert row.subs[0].plan["legend"] == "Gem 10 · Grind +5"


def test_gem_goes_where_it_adds_the_most_efficiency_not_the_biggest_number():
    rune = _rune((RES, 4, 0, 0), (SPD, 4, 0, 0))  # RES +7 is worth less than SPD +6
    assert rune_upgrade_plan(rune, "legend") == [SubUpgrade(), SubUpgrade(gem=10, grind=5)]


def test_gem_turns_a_flat_stat_into_one_that_suits_the_rune():
    tank = _rune((ATK, 8, 0, 0), (DEF_FLAT, 18, 0, 0), (SPD, 24, 0, 0), (DEF, 5, 0, 0), slot=6, main=(RES, 48))
    plan = rune_upgrade_plan(tank, "hero")
    assert plan == [SubUpgrade(grind=7), SubUpgrade(stat=HP, gem=11, grind=7), SubUpgrade(grind=4), SubUpgrade(grind=7)]
    assert rune_efficiency(_apply(tank, plan)) == rune_efficiency_max(tank, "hero") > 109

    def target(*others, **rune):
        return rune_upgrade_plan(_rune((HP_FLAT, 200, 0, 0), *((eff, 12, 0, 0) for eff in others), **rune), "legend")[0].stat

    assert target(CR, CD, SPD, slot=1, main=(3, 160)) == ATK
    assert target(CR, CD, ATK, slot=1, main=(3, 160)) == HP  # ATK is there already; slot 1 never has DEF
    assert target(CR, CD, SPD, slot=3, main=(5, 160)) == HP  # slot 3 never has ATK
    assert target(CR, CD, SPD, slot=6, main=(HP, 63)) == DEF  # scales with HP, not with ATK
    assert target(SPD, ACC, RES, slot=5, main=(1, 2448), set_id=5) == ATK  # a Rage rune deals damage
    assert target(HP, DEF, SPD, slot=5, main=(1, 2448)) == ACC  # no use for ATK without crits
    lone_crit = _rune((DEF_FLAT, 13, 0, 0), (DEF, 31, 0, 0), (SPD, 5, 0, 0), (CD, 5, 0, 0), slot=5, main=(1, 2448))
    assert rune_upgrade_plan(lone_crit, "legend")[3].stat == HP  # one low CD roll does not make a damage rune


def test_gem_leaves_good_substats_alone():
    crit = dict(slot=1, main=(3, 160))
    plan = rune_upgrade_plan(_rune((RES, 5, 0, 0), (CR, 20, 0, 0), (CD, 20, 0, 0), (SPD, 20, 0, 0), **crit), "legend")
    assert plan[0] == SubUpgrade(stat=ATK, gem=13, grind=10)  # one low roll that does nothing for a damage rune
    plan = rune_upgrade_plan(_rune((RES, 15, 0, 0), (CR, 20, 0, 0), (CD, 20, 0, 0), (SPD, 20, 0, 0), **crit), "legend")
    assert not any(up.gem for up in plan)
    assert rune_upgrade_plan(_rune((HP, 12, 0, 0), (SPD, 20, 0, 0)), "legend") == [SubUpgrade(grind=10), SubUpgrade(grind=5)]


def test_card_names_the_new_stat(monkeypatch):
    monkeypatch.setitem(i18n._translations, "de", de.STRINGS)
    row = _build_row(_rune((DEF_FLAT, 18, 0, 0), (SPD, 24, 0, 5)), "")
    assert row.subs[0].plan["legend"] == "Gem HP 13% · Grind +10%"
