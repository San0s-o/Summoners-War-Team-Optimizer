import gzip
import hashlib
import json
from threading import Event

import pytest

from desktop_app.domain import monster_catalog
from desktop_app.domain.monster_db import MonsterDB
from desktop_app.domain.monster_equivalents import build_equivalent_groups, equivalent_monster_ids


def _compressed_catalog(name):
    return gzip.compress(json.dumps({
        "schema": 1,
        "monsters": [{"com2us_id": 17612, "name": name, "base_stars": 4}],
        "skills": {"9801": {"name": "New skill", "max_level": 5}},
    }).encode(), mtime=0)


def test_catalog_is_loaded_and_bad_download_leaves_previous_file(tmp_path, monkeypatch):
    bundled = tmp_path / "assets"
    bundled.mkdir()
    (bundled / "monsters.json").write_text('{"monsters":[{"com2us_id":17612,"name":"Bundled"}]}')
    (bundled / "monster_meta.json").write_text('{"17612":{"base_stars":3}}')
    cache = tmp_path / "cache"
    old = _compressed_catalog("Previous")
    cache.mkdir()
    path = cache / monster_catalog.CATALOG_FILENAME
    path.write_bytes(old)
    db = MonsterDB(bundled / "monsters.json", catalog_dir=cache)

    def serve(url, limit):
        if url.endswith(monster_catalog.CHECKSUM_FILENAME):
            return hashlib.sha256(_compressed_catalog("Current")).hexdigest().encode()
        return old

    monkeypatch.setattr(monster_catalog, "_download", serve)
    with pytest.raises(ValueError, match="checksum"):
        monster_catalog.refresh(cache, force=True)
    assert path.read_bytes() == old

    monkeypatch.setattr(monster_catalog, "_download", lambda url, limit: (
        serve(url, limit) if url.endswith(monster_catalog.CHECKSUM_FILENAME) else _compressed_catalog("Current")
    ))
    assert monster_catalog.refresh(cache, force=True) == "updated"
    db.load()
    assert db.name_for(17612) == "Current"
    assert db._by_id[17612].base_stars == 4
    assert db.skill_names[9801] == "New skill"
    assert monster_catalog.refresh(cache) == "skipped"
    assert monster_catalog.refresh(cache, force=True) == "current"

    path.write_bytes(b"corrupt")
    db.load()
    assert db.name_for(17612) == "Bundled"
    assert db._by_id[17612].base_stars == 3


def test_missing_icons_use_cache_without_replacing_bundled_artwork(tmp_path, monkeypatch):
    assets = tmp_path / "assets"
    cache = tmp_path / "cache"
    (assets / "icons").mkdir(parents=True)
    cache.mkdir()
    bundled = assets / "icons" / "17612.png"
    bundled.write_bytes(b"bundled icon")
    catalog = monster_catalog.decode_catalog(_compressed_catalog("Previous"))
    catalog["monsters"][0]["image_filename"] = "unit_test.png"
    catalog["skills"]["9801"]["icon_filename"] = "skill_test.png"
    (cache / monster_catalog.CATALOG_FILENAME).write_bytes(gzip.compress(json.dumps(catalog).encode()))

    downloaded = []
    png = b"\x89PNG\r\n\x1a\n" + b"icon"

    def serve(url, limit):
        downloaded.append(url)
        return png

    monkeypatch.setattr(monster_catalog, "_download", serve)
    monster_catalog.refresh_icons(cache, assets, stop=Event())
    assert len(downloaded) == 1
    assert downloaded[0].endswith("/skills/skill_test.png")
    db = MonsterDB(assets / "monsters.json", catalog_dir=cache)
    db.load()
    assert db.asset_path("icons/17612.png") == bundled
    assert db.asset_path("skills/skill_test.png").read_bytes() == png


def test_catalog_pairs_only_matching_forms_across_families(tmp_path):
    collab = {
        "com2us_id": 99114, "name": "Collab", "skill_group_id": 99100, "family_id": 99100,
        "obtainable": True, "element": "Light", "awaken_level": 1, "natural_stars": 5,
        "max_lvl_hp": 12000, "max_lvl_attack": 700, "max_lvl_defense": 800, "speed": 108,
        "crit_rate": 15, "crit_damage": 50, "resistance": 15, "accuracy": 0,
    }
    original = {**collab, "com2us_id": 99214, "name": "Original", "family_id": 99200}
    assert build_equivalent_groups([
        collab, original,
        {**original, "com2us_id": 99213, "element": "Wind"},
        {**original, "com2us_id": 99204, "awaken_level": 0},
        {**original, "com2us_id": 99314, "speed": 109},
        {**original, "com2us_id": 99414, "skill_group_id": 99400},
    ]) == [[99114, 99214]]

    cache = tmp_path / "monster-catalog"
    cache.mkdir()
    catalog = monster_catalog.decode_catalog(_compressed_catalog("Previous"))
    catalog["equivalent_monsters"] = [[99114, 99214]]
    (cache / monster_catalog.CATALOG_FILENAME).write_bytes(gzip.compress(json.dumps(catalog).encode()))
    assert equivalent_monster_ids(tmp_path, 99214) == (99114, 99214)
    assert equivalent_monster_ids(tmp_path, 99213) == (99213,)
