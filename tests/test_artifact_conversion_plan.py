from dataclasses import replace

from PySide6.QtWidgets import QApplication

from desktop_app.domain.models import AccountData, Artifact
from desktop_app.engine.efficiency import (
    ArtifactConversion, artifact_conversion_plan, artifact_efficiency, artifact_efficiency_max,
)
from desktop_app.ui.artifact_optimization_widget import ArtifactOptimizationWidget

HP, ATK, DEF = 100, 101, 102
SPD_UP, CD_TAKEN, DRAIN = 206, 214, 215
ADD_HP, ADD_ATK, ADD_DEF, CD_GOOD, CD_BAD, ATK_DEF_UP = 218, 219, 220, 222, 223, 226
ON_FIRE, FROM_FIRE, FROM_WATER, S1_CD = 300, 305, 306, 400


def _art(*subs, main=ATK, art_id=1):
    """subs: (effect, value, rolls) or (effect, value, rolls, and the two conversion counters of the export)"""
    return Artifact(artifact_id=art_id, occupied_id=0, slot=1, type_=1, attribute=1, rank=5, level=15, original_rank=5,
                    pri_effect=(main, 100), sec_effects=[[*sub, *(0, 0)[len(sub) - 3:]] for sub in subs])


def test_what_does_not_suit_the_artifact_goes_first():
    art = _art((ON_FIRE, 15, 2), (FROM_WATER, 6, 0), (CD_GOOD, 12, 1), (S1_CD, 4, 0))  # damage: S1 CD is lower but useful
    plan = artifact_conversion_plan(art)
    assert plan == ArtifactConversion(index=1, effect=ADD_ATK, value=6)
    art.sec_effects[1] = [plan.effect, plan.value, 0, 1, 0]
    assert artifact_efficiency(art) == artifact_efficiency_max(_art((ON_FIRE, 15, 2), (FROM_WATER, 6, 0), (CD_GOOD, 12, 1),
                                                                    (S1_CD, 4, 0)))


def test_the_new_effect_follows_main_stat_and_role():
    def target(main, *effects):
        return artifact_conversion_plan(_art((SPD_UP, 4, 0), *((eff, 12, 1) for eff in effects), main=main)).effect

    assert target(ATK, ON_FIRE) == ADD_ATK
    assert target(ATK, ADD_ATK) == CD_GOOD  # never twice the same
    assert target(DEF, ON_FIRE, S1_CD) == ADD_DEF
    assert target(HP, ON_FIRE, S1_CD) == ADD_HP
    assert target(HP, FROM_FIRE, FROM_WATER) == CD_TAKEN
    assert target(HP, FROM_FIRE, CD_TAKEN) == ATK_DEF_UP
    # additional damage by another stat goes before the matching one, unless it got the power-ups
    assert artifact_conversion_plan(_art((ADD_HP, 0.2, 0), (ADD_ATK, 3, 0), (DRAIN, 15, 1), main=HP)).index == 1
    assert artifact_conversion_plan(_art((ADD_HP, 0.2, 0), (ADD_DEF, 15, 3), (DRAIN, 15, 1), main=HP)).index == 0


def test_recovery_and_accuracy_count_the_same_for_every_skill():
    for skills in ((404, 405, 406), (407, 408, 409)):
        assert len({artifact_efficiency(_art((effect, 12, 1))) for effect in skills}) == 1


def test_good_or_already_converted_artifacts_stay():
    good = _art((ON_FIRE, 10, 1), (ADD_ATK, 4, 0), (CD_GOOD, 6, 0), (CD_BAD, 24, 1))
    for flags in ((1, 0), (0, 1)):  # the export counts conversions in two places
        converted = _art((ON_FIRE, 10, 1), (FROM_FIRE, 4, 0), (DRAIN, 5, 0, *flags))
        assert artifact_conversion_plan(converted) is None
    assert artifact_conversion_plan(good) is None
    intangible = _art((ON_FIRE, 10, 1), (FROM_FIRE, 4, 0))
    assert artifact_conversion_plan(intangible) is not None
    assert artifact_conversion_plan(replace(intangible, attribute=98)) is None
    assert artifact_efficiency_max(good) == artifact_efficiency(good)


def test_artifact_page_sorts_both_ways_and_by_max():
    app = QApplication.instance() or QApplication([])
    low, good, mixed = (_art((FROM_FIRE, 4, 0), (ON_FIRE, 5, 0), art_id=1), _art((ON_FIRE, 20, 3), art_id=2),
                        _art((FROM_FIRE, 4, 0), (ON_FIRE, 15, 2), art_id=3))
    page = ArtifactOptimizationWidget()
    page.set_account(AccountData(artifacts=[good, low, mixed]))

    def shown():
        return [page.model.index(i, 0).data(256).art.artifact_id for i in range(page.model.rowCount())]  # Qt.UserRole

    assert shown() == [2, 3, 1]
    page.btn_direction.click()
    assert shown() == [1, 3, 2]
    page.combo_sort.setCurrentIndex(1)  # best possible efficiency
    page.btn_direction.click()
    assert shown() == [3, 2, 1]
    page.combo_sort.setCurrentIndex(5)  # all have the same type: the best one stays first either way
    assert shown()[0] == 2
    page.btn_direction.click()
    assert shown()[0] == 2
    page.deleteLater()
