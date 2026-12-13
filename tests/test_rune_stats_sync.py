import json
from types import SimpleNamespace

import requests

from desktop_app.domain.rune_stats import available_stats
from desktop_app.services import rune_stats_sync as sync


def test_shared_rune_statistics_flow_between_installations(tmp_path, monkeypatch):
    sender = tmp_path / "sender"
    recipient = tmp_path / "recipient"
    source = sender / "swex-inbox" / "rune-stats" / "31214.json"
    collab_id = 30614  # Light Nobara Kugisaki, the counterpart of Light Aya.
    source.parent.mkdir(parents=True)
    aggregate = {
        "monster_id": 31214,
        "server_id": 6,
        "observed_at": 1500000000,
        "runeset": [{"set_list": [13, 15], "count": 457}],
        "primary_effect": [{"slot_id": 6, "effect_id": 2, "count": 1413}],
        "secondary_effect": [],
    }
    source.write_text(json.dumps({**aggregate, "unrelated_profile_field": 123}), encoding="utf-8")
    monkeypatch.setattr(sync, "_load_online_config", lambda: {"supabase_url": "mock", "supabase_anon_key": "mock"})
    monkeypatch.setattr(sync, "load_local_license_session", lambda: SimpleNamespace(session_token="swto-session"))
    uploads = []

    def rpc(_config, name, data):
        if name == "put_rune_stat_catalog":
            assert data["p_session_token"] == "swto-session"
            uploads.append(data["p_stats"])
            return True
        assert name in ("get_rune_stat_catalog", "get_artifact_stat_catalog")
        assert data == {"p_monster_ids": (collab_id, 31214), "p_server_id": 6}
        return uploads[-1:] if name == "get_rune_stat_catalog" else []

    monkeypatch.setattr(sync, "_rpc", rpc)
    sync.sync_rune_stats(sender, (), 6, share=False, download=False)
    assert not uploads
    sync.sync_rune_stats(sender, (), 6, share=True, download=False)
    sync.sync_rune_stats(sender, (), 6, share=True, download=False)
    assert uploads == [aggregate]

    assert sync.sync_rune_stats(recipient, (collab_id,), 6, share=False, download=True)
    assert available_stats(recipient, 6, collab_id) == aggregate
    assert not (recipient / "swex-inbox").exists()

    updated = {**aggregate, "observed_at": aggregate["observed_at"] + 100,
               "runeset": [{"set_list": [13, 15], "count": 489}]}
    source.write_text(json.dumps(updated), encoding="utf-8")
    sync.sync_rune_stats(sender, (), 6, share=True, download=False)
    assert uploads == [aggregate, updated]
    sync.sync_rune_stats(recipient, (collab_id,), 6, share=False, download=True)
    assert available_stats(recipient, 6, collab_id) == updated

    def offline(*_args):
        raise requests.ConnectionError

    monkeypatch.setattr(sync, "_rpc", offline)
    assert not sync.sync_rune_stats(recipient, (collab_id,), 6, share=False, download=True)
    assert available_stats(recipient, 6, collab_id) == updated


def test_artifact_sharing_uses_a_separate_opt_in_and_catalog(tmp_path, monkeypatch):
    sender = tmp_path / "sender"
    recipient = tmp_path / "recipient"
    source = sender / "swex-inbox" / "artifact-stats" / "31214.json"
    source.parent.mkdir(parents=True)
    stats = {
        "monster_id": 31214, "server_id": 6, "observed_at": 1780000000,
        "primary_effect": [{"slot_id": 1, "effect_id": 100, "count": 50}],
        "secondary_effect": [{"slot_id": 2, "effect_id": 300, "count": 15}],
    }
    source.write_text(json.dumps({**stats, "wizard_id": 123}), encoding="utf-8")
    monkeypatch.setattr(sync, "_load_online_config", lambda: {"supabase_url": "mock", "supabase_anon_key": "mock"})
    monkeypatch.setattr(sync, "load_local_license_session", lambda: SimpleNamespace(session_token="swto-session"))
    uploads = []

    def rpc(_config, name, data):
        if name == "put_artifact_stat_catalog":
            uploads.append(data["p_stats"])
            return True
        if name == "get_artifact_stat_catalog":
            assert data["p_monster_ids"] == (30614, 31214)
            return uploads[-1:]
        assert name == "get_rune_stat_catalog"
        return []

    monkeypatch.setattr(sync, "_rpc", rpc)
    sync.sync_rune_stats(sender, (), 6, share=True, download=False)
    assert not uploads
    for _ in range(2):
        sync.sync_rune_stats(sender, (), 6, share=False, download=False, share_artifacts=True)
    assert uploads == [stats]
    assert sync.sync_rune_stats(recipient, (30614,), 6, share=False, download=True)
    assert available_stats(recipient, 6, 30614, "artifact") == stats
    assert not available_stats(recipient, 6, 30614)
