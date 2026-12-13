"""Build the versioned data-only catalog consumed by the desktop app."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from typing import Any

import requests

from desktop_app.domain.monster_equivalents import build_equivalent_groups
from desktop_app.tools.update_monster_db import fetch_all_monsters, fetch_all_skills, monster_record


def build_catalog(session: requests.Session, previous: dict[str, Any] | None = None) -> dict[str, Any]:
    print("Fetching monsters from SWARFARM.", flush=True)
    monsters = fetch_all_monsters(session, verify_complete=True)
    print(f"Fetched {len(monsters)} monsters. Fetching skills.", flush=True)
    caps, detailed_ids, skill_defs, skill_meta = fetch_all_skills(session, verify_complete=True)

    previous = previous or {}
    min_monsters = max(3000, len(previous.get("monsters", [])) * 0.95)
    min_skills = max(5000, len(previous.get("skills", {})) * 0.95)
    if len({monster.com2us_id for monster in monsters}) < min_monsters or len(skill_defs) < min_skills:
        raise RuntimeError(f"Unexpectedly small catalog: {len(monsters)} monsters, {len(skill_defs)} skills.")

    referenced_skills = {skill_id for monster in monsters for skill_id in monster.skills}
    if len(detailed_ids & referenced_skills) < len(referenced_skills) * 0.95:
        raise RuntimeError("Too many referenced skills are missing effect information.")

    records = {}
    for monster in monsters:
        record = monster_record(
            monster, f"icons/{monster.com2us_id}.png", caps, skill_defs, skill_meta,
        )
        records[monster.com2us_id] = {
            **record,
            **monster.metadata,
            "image_filename": monster.image_filename,
        }
    return {
        "schema": 1,
        "monsters": [records[mid] for mid in sorted(records)],
        "skills": {str(skill_id): skill for skill_id, skill in skill_defs.items()},
        "equivalent_monsters": build_equivalent_groups(records.values()),
    }


def write_catalog(catalog: dict[str, Any], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(catalog, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    compressed = gzip.compress(payload, mtime=0)
    (out_dir / "monster-catalog.json.gz").write_bytes(compressed)
    (out_dir / "monster-catalog.sha256").write_text(hashlib.sha256(compressed).hexdigest() + "\n", encoding="ascii")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    previous = json.loads(gzip.decompress(args.previous.read_bytes())) if args.previous else None
    with requests.Session() as session:
        session.headers.update({
            "User-Agent": "SWTO-MonsterCatalog-Publisher/1.0",
            "Accept": "application/json",
        })
        catalog = build_catalog(session, previous)
    write_catalog(catalog, args.out)
    print(f"Built catalog with {len(catalog['monsters'])} monsters and {len(catalog['skills'])} skills.")


if __name__ == "__main__":
    main()
