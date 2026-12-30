"""Rune tab: what the stones in stock improve right now, and what to do with runes below +12."""
from collections import Counter
from dataclasses import replace

from PySide6.QtCore import QEvent, QObject
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop_app import i18n
from desktop_app.domain.models import AccountData, Relic, Rune, Unit
from desktop_app.engine import efficiency as eff
from desktop_app.engine.efficiency import SubUpgrade, rune_checks, rune_efficiency, stock_plans, worn_runes
from desktop_app.i18n import de
from desktop_app.importer.sw_json_importer import load_account_from_data
from desktop_app.ui.relic_overview_widget import RelicOverviewWidget
from desktop_app.ui.rune_optimization_widget import RuneOptimizationWidget
from desktop_app.ui.widgets.card_grid import CardGridView, CardListModel

HP_FLAT, HP, ATK, DEF, SPD, CR, CD, RES, ACC = 1, 2, 4, 6, 8, 9, 10, 11, 12
GEM, GRIND, ANY_GEM, ANY_GRIND, OLD_GEM, OLD_GRIND = 1, 2, 3, 4, 5, 6  # craft_type
VIOLENT, WILL, ANY = 13, 15, 99


def _stone(kind, set_id, stat, grade=5):
    return kind, set_id * 10000 + stat * 100 + grade


def _rune(rune_id, *subs, worn=False, level=15, slot=2, main=(SPD, 42), set_id=VIOLENT, rune_class=6, quality=5):
    return Rune(rune_id, slot, set_id, quality, rune_class, level, main, (0, 0), [(*s, 0, 0)[:4] for s in subs],
                1 if worn else 0, 7 if worn else 0, quality)


def _account(*runes, stones=(), **fields):
    return AccountData(runes=list(runes), rune_stones=dict(Counter(stones)), **fields)


def test_import_keeps_gems_and_grinds_apart_and_knows_locked_runes():
    item = {"craft_type_id": 130805, "amount": 2}
    account = load_account_from_data({
        "unit_list": [], "runes": [], "rune_craft_item_list": [{**item, "craft_type": 1}, {**item, "craft_type": 2, "amount": 3}],
        "rune_lock_list": [{"rune_id": 5, "lock_type": 1}],
    })
    assert account.rune_stones == {(GEM, 130805): 2, (GRIND, 130805): 3} and account.locked_rune_ids == {5}


def test_only_stones_in_stock_are_planned_and_each_one_once():
    subs = (HP, 16), (ATK, 14), (DEF, 5), (CR, 12)
    grind = _stone(GRIND, VIOLENT, HP)
    account = _account(_rune(1, *subs), _rune(2, *subs, worn=True), stones=[grind])
    plans = stock_plans(account)
    assert list(plans) == [2] and plans[2].stones == [grind]  # the worn one gets it
    assert plans[2].subs == [SubUpgrade(grind=10), SubUpgrade(), SubUpgrade(), SubUpgrade()]
    assert plans[2].efficiency > rune_efficiency(account.runes[1])

    weak = _rune(3, (HP, 5), (CR, 4), worn=True)
    assert list(stock_plans(_account(weak, account.runes[1], stones=[grind]))) == [2]  # the better one of two worn ones
    account.rune_stones = {grind: 2, _stone(GRIND, WILL, ATK): 9}  # Will stones do not fit
    plans = stock_plans(account)
    assert {rid: p.stones for rid, p in plans.items()} == {1: [grind], 2: [grind]}


def test_gem_needs_a_gem_and_not_only_the_grind_for_it():
    rune = _rune(1, (HP_FLAT, 200), (ATK, 14, 0, 10), (CR, 12), (CD, 14), worn=True)
    assert stock_plans(_account(rune, stones=[_stone(GRIND, VIOLENT, HP)])) == {}
    plan = stock_plans(_account(rune, stones=[_stone(GRIND, VIOLENT, HP), _stone(GEM, VIOLENT, HP, 4)]))[1]
    assert plan.subs[0] == SubUpgrade(gem=11, grind=10, stat=HP) and len(plan.stones) == 2


def test_immemorial_stones_fit_every_set_and_ancient_runes_take_ancient_ones():
    subs = (HP, 16), (ATK, 14, 0, 10), (CR, 12), (CD, 14)
    normal, ancient = _rune(1, *subs, worn=True), _rune(1, *subs, worn=True, rune_class=16, quality=15)
    own, immemorial, old = _stone(GRIND, VIOLENT, HP), _stone(ANY_GRIND, ANY, HP), _stone(OLD_GRIND, VIOLENT, HP, 15)
    assert stock_plans(_account(normal, stones=[immemorial]))[1].stones == [immemorial]
    assert stock_plans(_account(normal, stones=[immemorial, own]))[1].stones == [own]
    assert stock_plans(_account(normal, stones=[old])) == {} == stock_plans(_account(ancient, stones=[immemorial, own]))
    assert stock_plans(_account(ancient, stones=[old]))[1].subs[0] == SubUpgrade(grind=12)


def test_a_grind_is_only_replaced_if_the_average_stone_beats_it():
    stones = [_stone(GRIND, VIOLENT, HP, 5)]
    assert stock_plans(_account(_rune(1, (HP, 16, 0, 6), worn=True), stones=stones))
    assert not stock_plans(_account(_rune(1, (HP, 16, 0, 8), worn=True), stones=stones))


def test_an_unworn_rune_has_to_beat_the_weakest_worn_one_of_its_kind():
    grind = _stone(GRIND, VIOLENT, HP)
    strong = _rune(1, (HP, 30, 0, 10), (SPD, 15), (CR, 12), worn=True)
    assert stock_plans(_account(strong, _rune(2, (HP, 8)), stones=[grind])) == {}
    assert stock_plans(_account(strong, _rune(2, (HP, 38), (SPD, 15), (CR, 12)), stones=[grind]))
    assert stock_plans(_account(_rune(2, (HP, 38), slot=4), stones=[grind])) == {}  # nobody wears one like that


def test_power_ups_raise_the_first_substats_and_then_add_new_ones():
    hero = eff._outcomes(_rune(1, (HP, 8), (CR, 6), (CD, 7), level=0, quality=4), True)
    assert all(len(r.sec_eff) == 4 for r in hero)  # three power-ups on the three it has, the fourth adds one
    assert max(r.sec_eff[0][1] for r in hero) == 8 + 3 * 8
    late = eff._outcomes(_rune(1, (HP, 8), (CR, 6), (CD, 7), level=9, quality=4), False)
    assert {r.sec_eff[:3] == [(HP, 8, 0, 0), (CR, 6, 0, 0), (CD, 7, 0, 0)] for r in late} == {True}
    assert {r.sec_eff[3][0] for r in late} == {1, 3, 4, 5, 6, 11, 12}  # SPD is the main stat
    legend = eff._outcomes(_rune(1, (HP, 8), (CR, 6), (CD, 7), (ACC, 8), level=6), True)
    assert max(r.sec_eff[1][1] for r in legend) == 6 + 2 * 6
    assert len(eff._outcomes(_rune(1, level=0, quality=1), False)) > 100  # no substat yet


def test_verdicts():
    worn = _rune(1, (HP, 16, 0, 7), (CR, 12), (CD, 14), (DEF, 16, 0, 7), worn=True)
    good = _rune(2, (HP, 24), (CR, 12), (CD, 21), level=9, quality=4)
    lucky = _rune(3, (HP, 8), (CR, 6), (CD, 4), (ACC, 8), level=0)
    bad = _rune(4, (HP, 5), (CR, 4), (CD, 4), level=9, quality=4)
    checks = rune_checks(_account(worn, good, lucky, bad))
    assert {rid: c.verdict for rid, c in checks.items()} == {2: "raise", 3: "test", 4: "sell"}
    assert checks[2].weakest == round(eff.rune_efficiency_max(worn, "hero"), 1) and checks[3].average < checks[3].weakest < checks[3].best
    better = _rune(9, (HP, 24, 0, 7), (CR, 18), (CD, 14), (DEF, 16, 0, 7), worn=True)
    assert [rune_checks(_account(*pair, bad))[4].rival for pair in ((worn, better), (better, worn))] == [worn, worn]
    assert rune_checks(_account(worn, bad, locked_rune_ids={4}))[4].verdict == "keep"
    assert rune_checks(_account(worn, _rune(4, *((s[0], s[1]) for s in bad.sec_eff), level=9, quality=4, worn=True)))[4].verdict == "keep"


def test_worn_in_any_content():
    account = _account(*(_rune(i, (HP, 5)) for i in range(1, 6)), _rune(6, (HP, 5), worn=True))
    account.rta_rune_equip = {10: [1]}
    account.guild_rune_equip = {10: [2]}
    account.arena_rune_equip = {10: [3]}
    account.deck_equip = {"deck_1_1": ({10: [4]}, {10: [99]})}  # 99 is an artifact
    assert worn_runes(account) == {1: (10, "rta"), 2: (10, "siege"), 3: (10, "arena"), 4: (10, "deck_1_1"), 6: (7, "")}


def test_only_monsters_at_6_stars_level_40_count_as_wearers():
    worn = _rune(1, (HP, 30, 0, 7), (CR, 18), (CD, 21), worn=True), _rune(2, (HP, 5), worn=True)
    low = _rune(3, (HP, 5), (CR, 4), (CD, 4), level=9, quality=4, worn=True)
    account = _account(*worn, low, stones=[_stone(GRIND, VIOLENT, HP)])
    for level, grade, wearer in ((40, 6, True), (35, 6, False), (35, 5, False)):
        account.units_by_id = {7: Unit(7, 10001, 1, level, grade, 700, 750, 650, 102, 15, 0, 15, 50)}
        assert set(worn_runes(account)) == ({1, 2, 3} if wearer else set()) and bool(stock_plans(account)) == wearer
    account.units_by_id[8] = Unit(8, 10001, 1, 40, 6, 700, 750, 650, 102, 15, 0, 15, 50)
    account.rta_rune_equip = {8: [1]}
    assert worn_runes(account) == {1: (8, "rta")}  # the grown one that also wears it
    check = rune_checks(account)[3]
    assert check.rival is worn[0] and check.verdict == "sell"


def test_runes_that_must_not_be_sold():
    worn = [_rune(i, (HP, 30, 0, 7), (CR, 18), (CD, 21), (SPD, 18, 0, 4), worn=True, slot=4, main=(ATK, 63)) for i in (1, 2, 3)]
    fast = _rune(5, (SPD, 17), (RES, 4), (ACC, 4), level=9, quality=4, slot=4, main=(ATK, 47))
    assert rune_checks(_account(*worn, fast))[5].verdict == "sell"  # no roll left for SPD
    fast = _rune(5, (SPD, 12), (RES, 4), (ACC, 4), level=6, quality=4, slot=4, main=(ATK, 47))
    assert rune_checks(_account(*worn, fast))[5].verdict == "test"  # can still get to 18
    flat = _rune(6, (HP, 24), (CR, 12), (CD, 21), level=9, quality=4, slot=4, main=(1, 1440))
    assert rune_checks(_account(*worn, flat))[6].verdict == "sell"
    # nobody wears one, or the only one is outstanding while the rest of the account is weaker
    assert rune_checks(_account(*worn, _rune(7, (HP, 5), level=9, slot=6, main=(ATK, 47))))[7].verdict == "test"
    usual = [_rune(10 + i, (HP, 10), (CR, 6), worn=True, slot=6, main=(ATK, 63)) for i in range(5)]
    decent = _rune(8, (HP, 16), (CR, 12), (CD, 14), level=9, quality=4, slot=4, main=(ATK, 47))
    assert rune_checks(_account(worn[0], *usual, decent))[8].verdict == "test"


def test_filters_in_the_rune_tab(monkeypatch):
    monkeypatch.setitem(i18n._translations, "de", de.STRINGS)
    app = QApplication.instance() or QApplication([])
    subs = (HP, 16), (ATK, 14), (DEF, 5), (CR, 12)
    grind = _stone(GRIND, VIOLENT, HP)
    account = _account(_rune(1, *subs), _rune(2, *subs, worn=True), _rune(3, *subs, slot=6), _rune(4, *subs[:3], level=9, quality=4),
                       stones=[grind, grind])
    tab = RuneOptimizationWidget(monster_name_fn=lambda _uid: "Lushen")
    tab.set_account(account)

    def shown():
        return [r.rune.rune_id for r in tab.model._rows]

    assert sorted(shown()) == [1, 2, 3]
    tab._stock_chip.setChecked(True)
    assert shown() == [2, 1] and tab._delegate.tier == "stock"
    row = tab.model._rows[0]
    assert row.stock_max > row.eff and "+10%" in row.subs[0].plan["stock"] and "(Legend)" in tab.model._tooltip_fn(row)
    tab._low_chip.setChecked(True)
    assert shown() == [4] and not tab._stock_chip.isChecked()
    verdict = tab.model._rows[0].check.verdict
    row = tab.model._rows[0]
    assert row.check.rival is account.runes[1] and tab.model._tooltip_fn(row).count("<img") == 1  # both cards in one picture
    row.check = replace(row.check, rival=None)
    assert "ATK" in tab.model._tooltip_fn(row) and i18n.tr(f"rune_opt.check_{verdict}") not in tab.model._tooltip_fn(row)
    assert not tab._verdict_chips[verdict].isHidden() and "1" in tab._verdict_chips[verdict].text()
    tab._verdict_chips["sell" if verdict != "sell" else "raise"].setChecked(True)
    assert shown() == []
    tab._on_reset_filters()
    assert shown() == [4]  # the reset clears the filters, not the view
    tab._all_chip.setChecked(True)
    assert sorted(shown()) == [1, 2, 3] and tab._verdict_chips[verdict].isHidden()
    tab._slot_chips[6].setChecked(True)
    assert shown() == [3] and not tab.btn_reset_filters.isHidden()
    tab._on_reset_filters()
    tab._stock_chip.setChecked(True)
    tab.set_account(_account(_rune(1, *subs)))
    assert tab._stock_chip.isHidden() and tab._all_chip.isChecked() and shown() == [1]  # an export without stones
    tab.deleteLater()
    app.processEvents()


def test_relic_chips_combine():
    app = QApplication.instance() or QApplication([])
    tab = RelicOverviewWidget()
    account = _account()
    account.relics = [Relic(i, main, 3, 1, 1) for i, main in enumerate((100, 101, 102, 102))]
    tab.set_account(account)
    assert tab.table.rowCount() == 4 and tab.btn_reset_filters.isHidden()
    tab._main_chips[102].setChecked(True)
    assert tab.table.rowCount() == 2
    tab._main_chips[100].setChecked(True)
    assert tab.table.rowCount() == 3 and not tab.btn_reset_filters.isHidden()
    tab._on_reset_filters()
    assert tab.table.rowCount() == 4
    tab.deleteLater()
    app.processEvents()


def test_a_full_card_grid_settles_when_the_scroll_bar_goes():
    app = QApplication.instance() or QApplication([])

    class Resizes(QObject):
        count = 0

        def eventFilter(self, _view, event):
            self.count += event.type() == QEvent.Resize
            return False

    view, resizes = CardGridView(100, 90), Resizes()
    model = CardListModel(lambda _row: "", view)
    view.setModel(model)
    view.viewport().installEventFilter(resizes)
    view.resize(700, 420)
    view.show()
    QTest.qWait(150)
    full = view.viewport().width() // view.gridSize().width() * (view.viewport().height() // view.gridSize().height())
    model.set_rows([None] * (full + 1))
    QTest.qWait(150)
    assert view.verticalScrollBar().isVisible()
    resizes.count = 0
    model.set_rows([None] * full)
    QTest.qWait(400)
    assert not view.verticalScrollBar().isVisible() and resizes.count == 1  # it used to come and go forever
    view.deleteLater()
    app.processEvents()
