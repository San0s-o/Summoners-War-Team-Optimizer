from dataclasses import replace
import json

import numpy as np
import pytest

from desktop_app.domain.models import AccountData, Artifact, Rune, Unit
from desktop_app.domain.presets import Build, BuildStore
from desktop_app.engine import greedy_optimizer as greedy
from desktop_app.engine import gpu_combo_optimizer as combos


def _rune(rune_id, slot, set_id, owner=0):
    return Rune(
        rune_id=rune_id, set_id=set_id, slot_no=slot, rank=5, rune_class=6, upgrade_curr=15,
        pri_eff=(2, 63), prefix_eff=(0, 0), sec_eff=[], occupied_type=1 if owner else 0,
        occupied_id=owner,
    )


def test_auto_set_preferences_reward_completed_worn_and_learned_sets(monkeypatch):
    monkeypatch.setattr(greedy, "_rune_set_preferences_config", lambda: {10001: [5, 4]})
    account = AccountData(
        units_by_id={1: Unit(1, 10001, 1, 40, 6, 700, 750, 650, 102, 15, 0, 15, 50)},
        runes=[_rune(slot, slot, 13 if slot < 5 else 15, owner=1) for slot in range(1, 7)],
    )
    weights = greedy._automatic_rune_set_weights(account, 1, "siege", "attack", [Build()], [17])
    assert weights[17] > weights[4]
    assert weights[13] > weights[8]
    assert greedy._completed_rune_set_reward([13, 13, 13, 15, 15, 15], weights) == weights[15]
    assert greedy._completed_rune_set_reward([13, 13, 13, 25, 15, 15], weights) == weights[13] + weights[15]
    assert greedy._completed_rune_set_reward([1, 1, 1, 1, 1, 1], weights) == 3 * weights[1]
    assert greedy._automatic_rune_set_weights(account, 1, "siege", "attack", [Build(set_options=[["Energy"]])]) == {}


def test_gpu_prescreen_scores_completed_preferred_sets_without_requiring_them():
    matrices = {slot: combos._encode_runes([_rune(slot, slot, 13), _rune(slot + 10, slot, 1)])
                for slot in range(1, 7)}
    selections = np.array([[0, 0, 0, 0, 1, 1], [1, 1, 1, 1, 1, 1], [0, 1, 0, 1, 0, 1]])
    result, valid = combos._score_combinations_full(
        matrices, selections, None, None, None, None, combos.ScoringWeights.default(),
        100, 0, 0, 15, 15, 0, [], {}, 10000, 700, 700,
        auto_set_weights={13: 1400, 1: 450},
    )
    assert valid.all()
    assert result[0] > result[1] > result[2]


def test_imported_rune_statistics_influence_automatic_sets_without_a_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("SWOT_DATA_DIR", str(tmp_path))
    monster_id = 31214
    unit = Unit(1, monster_id, 1, 40, 6, 700, 750, 650, 102, 15, 0, 15, 50)
    account = AccountData(units_by_id={1: unit})
    before = greedy._automatic_rune_set_weights(account, 1, "siege", "attack", [Build()])
    folder = tmp_path / "swex-inbox" / "rune-stats"
    folder.mkdir(parents=True)
    file = folder / f"{monster_id}.json"
    file.write_text(json.dumps({
        "monster_id": monster_id,
        "runeset": [
            {"set_list": [13, 15], "count": 457},
            {"set_list": [13, 14], "count": 212},
            {"set_list": [10, 4], "count": -1},
        ],
    }), encoding="utf-8")
    after = greedy._automatic_rune_set_weights(account, 1, "siege", "attack", [Build()])
    assert greedy._local_rune_stat_sets(monster_id) == [13, 15, 14]
    assert greedy._local_rune_stat_sets(30614) == [13, 15, 14]
    assert greedy._local_rune_stat_sets(30613) == []
    assert after[13] > before[13] and after[15] > before[15]
    assert after[10] == before[10]
    assert greedy._automatic_rune_set_weights(account, 1, "siege", "attack", [Build(set_options=[["Energy"]])]) == {}
    file.write_text("invalid JSON", encoding="utf-8")
    assert greedy._automatic_rune_set_weights(account, 1, "siege", "attack", [Build()]) == before


@pytest.mark.parametrize("profile", ["balanced", "max_quality"])
def test_optimizer_chooses_sets_without_a_build_and_honors_manual_sets(profile, monkeypatch):
    monkeypatch.setattr(greedy, "_rune_set_preferences_config", lambda: {10001: [13]})
    monkeypatch.setattr(greedy, "_upload_cloud_build_preferences_for_request", lambda *_: None)
    runes = [_rune(slot, slot, 13) for slot in range(1, 7)]
    runes += [
        replace(_rune(slot + 10, slot, 1), sec_eff=[(8, 1, 0, 0)] if slot <= 3 else [])
        for slot in range(1, 7)
    ]
    account = AccountData(
        units_by_id={1: Unit(1, 10001, 1, 40, 6, 700, 750, 650, 102, 15, 0, 15, 50)},
        runes=runes,
        artifacts=[
            Artifact(1, 0, 1, 1, 1, 5, 15, pri_effect=(1, 1500)),
            Artifact(2, 0, 2, 2, 0, 5, 15, pri_effect=(1, 1500)),
        ],
    )
    req = greedy.GreedyRequest(
        mode="siege",
        unit_ids_in_order=[1],
        quality_profile=profile,
        workers=1,
        learned_rune_sets_by_uid={},
        multi_pass_enabled=False,
    )
    presets = BuildStore()
    result = greedy.optimize_greedy(account, presets, req)
    assert result.ok, result.message
    assert list(result.results[0].runes_by_slot.values()).count(0) == 0
    assert sum(rid < 10 for rid in result.results[0].runes_by_slot.values()) == 4
    assert len(result.results[0].runes_by_slot) == 6

    presets.set_unit_builds("siege", 1, [Build(set_options=[["Energy", "Energy", "Energy"]])])
    result = greedy.optimize_greedy(account, presets, req)
    assert result.ok, result.message
    assert set(result.results[0].runes_by_slot.values()) == set(range(11, 17))
