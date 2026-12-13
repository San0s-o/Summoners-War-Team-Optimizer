from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import requests

from desktop_app.domain.monster_equivalents import equivalent_monster_ids
from desktop_app.domain.rune_stats import StatKind, cloud_stats_path, read_stats, write_stats_file
from desktop_app.domain.swex_inbox import swex_inbox_dir
from desktop_app.services.license_service import _load_online_config, load_local_license_session


def _rpc(config: dict[str, str], name: str, data: dict[str, Any]) -> Any:
    response = requests.post(
        f"{config['supabase_url'].rstrip('/')}/rest/v1/rpc/{name}",
        headers={"apikey": config["supabase_anon_key"]},
        json=data,
        timeout=3,
    )
    response.raise_for_status()
    return response.json()


def _download(config: dict[str, str], data_dir: Path, monster_ids: tuple[int, ...], server_id: int, kind: StatKind) -> None:
    for offset in range(0, len(monster_ids), 200):
        batch = monster_ids[offset:offset + 200]
        rows = _rpc(config, f"get_{kind}_stat_catalog", {"p_monster_ids": batch, "p_server_id": server_id})
        if not isinstance(rows, list):
            raise ValueError(f"Invalid {kind} catalog response")
        for row in rows:
            if not isinstance(row, dict):
                continue
            monster_id = row.get("monster_id")
            if type(monster_id) is not int or monster_id not in batch:
                continue
            path = cloud_stats_path(data_dir, server_id, monster_id, kind)
            if read_stats(path, monster_id) != row:
                write_stats_file(path, json.dumps(row, separators=(",", ":")))


def _upload(config: dict[str, str], data_dir: Path, session_token: str, kind: StatKind) -> None:
    inbox = swex_inbox_dir(data_dir) / f"{kind}-stats"
    receipts = data_dir / f"cloud-{kind}-stats" / "sent"
    fields = ("monster_id", "server_id", "observed_at", "primary_effect", "secondary_effect")
    if kind == "rune":
        fields += ("runeset",)
    attempted = 0
    for path in sorted(inbox.glob("*.json")):
        if not path.stem.isascii() or not path.stem.isdecimal() or len(path.stem) > 7:
            continue
        stat = path.stat()
        signature = f"{stat.st_mtime_ns}:{stat.st_size}"
        receipt = receipts / path.name
        try:
            if receipt.read_text(encoding="ascii") == signature:
                continue
        except (OSError, UnicodeError):
            pass
        stats = read_stats(path, int(path.stem))
        if not all(type(stats.get(key)) is int and stats[key] > 0 for key in ("monster_id", "server_id", "observed_at")):
            continue
        aggregate = {key: stats.get(key) for key in fields}
        saved = _rpc(config, f"put_{kind}_stat_catalog", {"p_session_token": session_token, "p_stats": aggregate})
        if saved is True:
            write_stats_file(receipt, signature)
        attempted += 1
        if attempted >= 10:
            break


def sync_rune_stats(
    data_dir: Path, monster_ids: tuple[int, ...], server_id: int, *, share: bool, download: bool,
    share_artifacts: bool = False,
) -> bool:
    config = _load_online_config()
    if not config["supabase_url"] or not config["supabase_anon_key"]:
        return False
    downloaded = False
    if download and monster_ids:
        ids = tuple(sorted({mid for owned in monster_ids for mid in equivalent_monster_ids(data_dir, owned)}))
        downloaded = True
        for kind in ("rune", "artifact"):
            try:
                _download(config, data_dir, ids, server_id, kind)
            except (OSError, ValueError, requests.RequestException):
                downloaded = False
    if share or share_artifacts:
        session = load_local_license_session()
        if session is not None:
            for kind, allowed in (("rune", share), ("artifact", share_artifacts)):
                if allowed:
                    try:
                        _upload(config, data_dir, session.session_token, kind)
                    except (OSError, ValueError, requests.RequestException):
                        pass
    return downloaded
