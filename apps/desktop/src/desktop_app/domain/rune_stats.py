from __future__ import annotations

import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, Literal

from desktop_app.domain.monster_equivalents import equivalent_monster_ids
from desktop_app.domain.swex_inbox import swex_inbox_dir

StatKind = Literal["rune", "artifact"]


def read_stats(path: Path, monster_id: int) -> dict[str, Any]:
    try:
        with path.open("rb") as file:
            data = file.read(65537)
        stats = json.loads(data) if len(data) <= 65536 else None
    except (OSError, ValueError):
        return {}
    if not isinstance(stats, dict) or stats.get("monster_id") != monster_id:
        return {}
    return stats


def write_stats_file(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(data)
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def cloud_stats_path(data_dir: Path, server_id: int, monster_id: int, kind: StatKind = "rune") -> Path:
    return data_dir / f"cloud-{kind}-stats" / str(server_id) / f"{monster_id}.json"


def available_stats(data_dir: Path, server_id: int, monster_id: int, kind: StatKind = "rune") -> dict[str, Any]:
    inbox = swex_inbox_dir(data_dir) / f"{kind}-stats"

    def priority(stats: dict[str, Any]) -> tuple[bool, int, bool]:
        observed_at = stats.get("observed_at")
        return (bool(server_id and stats.get("server_id") == server_id),
                observed_at if type(observed_at) is int else 0,
                stats.get("monster_id") == monster_id)

    choices = (
        stats
        for mid in equivalent_monster_ids(data_dir, monster_id)
        for path in (inbox / f"{mid}.json", cloud_stats_path(data_dir, server_id, mid, kind))
        if (stats := read_stats(path, mid))
    )
    return max(choices, key=priority, default={})
