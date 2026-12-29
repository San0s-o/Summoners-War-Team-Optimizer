from desktop_app.domain.models import Rune
from desktop_app.engine.efficiency import SubUpgrade, rune_efficiency, rune_efficiency_max, rune_upgrade_plan
from desktop_app import i18n
from desktop_app.i18n import de
from desktop_app.ui.rune_optimization_widget import _build_row

HP, ATK, SPD, CR, ACC = 2, 4, 8, 9, 12


def _rune(*subs, rune_class=5):
    return Rune(rune_id=1, slot_no=2, set_id=13, rank=5, rune_class=rune_class, upgrade_curr=15, pri_eff=(8, 42),
                prefix_eff=(0, 0), sec_eff=list(subs), occupied_type=0, occupied_id=0)


def _apply(rune, plan):
    """The rune after following the plan: a gem replaces the rolled value and its old grind."""
    subs = [
        (eff, up.gem, 1, up.grind) if up.gem else (eff, val, gem, up.grind or grind)
        for (eff, val, gem, grind), up in zip(rune.sec_eff, plan)
    ]
    return _rune(*subs, rune_class=rune.rune_class)


def test_plan_names_missing_grinds_and_the_one_best_gem():
    rune = _rune((SPD, 20, 0, 3), (ATK, 14, 0, 10), (HP, 5, 0, 7), (CR, 12, 0, 0))
    assert rune_upgrade_plan(rune, "legend") == [
        SubUpgrade(grind=5),          # +3 can still become +5
        SubUpgrade(),                 # already fully ground
        SubUpgrade(gem=11, grind=10),  # the weak roll gets the gem, which also resets its grind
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
    row = _build_row(_rune((SPD, 20, 0, 3), (CR, 4, 0, 0), (HP, 14, 0, 10)), "")
    assert [sub.plan["legend"] for sub in row.subs] == ["Grind +5", "Gem 9%", ""]
    assert [sub.plan["hero"] for sub in row.subs] == ["Grind +4", "Gem 8%", ""]
    row = _build_row(_rune((SPD, 4, 0, 3)), "")
    assert row.subs[0].plan["legend"] == "Gem 12 · Grind +5"


def test_gem_goes_where_it_adds_the_most_efficiency_not_the_biggest_number():
    rune = _rune((1, 200, 0, 0), (SPD, 4, 0, 0))  # flat HP +350 is worth far less than SPD +8
    assert rune_upgrade_plan(rune, "legend") == [SubUpgrade(grind=550), SubUpgrade(gem=12, grind=5)]
