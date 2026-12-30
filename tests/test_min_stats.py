"""Minimum values are totals including the main stat of the artifacts: solver, error message and "current" column agree."""
import pytest

from desktop_app.domain.models import AccountData, Artifact, Rune, Unit
from desktop_app.domain.presets import Build, BuildStore
from desktop_app.engine import greedy_optimizer as g
from desktop_app.ui.widgets.unit_build_editor_widget import _current_stats


def _account():
    """9750 base HP + 6 x 1000 from runes; two HP and two ATK artifacts to choose from."""
    runes = [Rune(slot, slot, 13, 5, 6, 15, (1, 1000), (0, 0), [], 0, 0, 5) for slot in range(1, 7)]
    artifacts = [Artifact(kind * 10 + n, 0, kind, kind, 0, 5, 15, 5, main, [])
                 for kind in (1, 2) for n, main in enumerate(((100, 1500), (101, 100)))]
    unit = Unit(1, 10001, 1, 40, 6, 650, 700, 700, 100, 15, 0, 15, 50)
    account = AccountData(units_by_id={1: unit}, runes=runes, artifacts=artifacts)
    account.guild_rune_equip, account.guild_artifact_equip = {1: [1, 2, 3, 4, 5, 6]}, {1: [10, 21]}
    return account


def _solve(monkeypatch, profile, **minimum):
    monkeypatch.setattr(g, "_upload_cloud_build_preferences_for_request", lambda *_a: None)
    store = BuildStore()
    store.set_unit_builds("siege", 1, [Build(id="d", name="d", min_stats=minimum)])
    return g.optimize_greedy(_account(), store, g.GreedyRequest(
        mode="siege", unit_ids_in_order=[1], workers=2, time_limit_per_unit_s=2.0, quality_profile=profile,
        learned_rune_sets_by_uid={1: []}, multi_pass_enabled=False)).results[0]


@pytest.mark.parametrize("profile", ["balanced", "max_quality"])
def test_artifacts_help_to_reach_the_minimum(monkeypatch, profile):
    both = _solve(monkeypatch, profile, HP=9750 + 6000 + 3000)
    assert both.ok and set(both.artifacts_by_type.values()) == {10, 20}
    mixed = _solve(monkeypatch, profile, HP=9750 + 6000 + 1500, ATK=800)
    assert mixed.ok and len(set(mixed.artifacts_by_type.values()) & {10, 20}) == 1
    assert not _solve(monkeypatch, profile, HP=9750 + 6000 + 3001).ok


def test_message_names_the_highest_reachable_value(monkeypatch):
    monkeypatch.setattr(g, "tr", lambda key, **kw: f"{key} {kw}")
    # 18750 as above plus the 45 % three Energy sets could add
    assert f"'max': {18750 + 4387}" in _solve(monkeypatch, "balanced", HP=30000).message


def test_current_column_counts_worn_artifacts():
    stats = _current_stats(_account(), 1, "siege")
    assert (stats["HP"], stats["ATK"]) == (9750 + 6000 + 1500, 800)
