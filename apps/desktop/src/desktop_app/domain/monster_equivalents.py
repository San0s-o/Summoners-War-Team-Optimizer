from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from desktop_app.domain.monster_catalog import CATALOG_FILENAME, decode_catalog


_STAT_KEYS = ("max_lvl_hp", "max_lvl_attack", "max_lvl_defense", "speed",
              "crit_rate", "crit_damage", "resistance", "accuracy")

# Offline fallback generated from the SWARFARM monster catalog on 2026-12-13.
_BUNDLED_GROUPS: tuple[tuple[int, ...], ...] = (
    (24011, 24511), (24012, 24512), (24013, 24513), (24014, 24514),
    (24015, 24515), (24112, 24612), (24211, 24711), (24212, 24712),
    (24213, 24713), (24214, 24714), (24215, 24715), (24311, 24811),
    (24312, 24812), (24313, 24813), (24314, 24814), (24315, 24815),
    (24411, 24911), (24412, 24912), (24413, 24913), (24414, 24914),
    (24415, 24915), (26213, 26713), (26311, 26811), (26312, 26812),
    (26313, 26813), (26314, 26814), (26315, 26815), (26411, 26911),
    (26412, 26912), (26413, 26913), (26414, 26914), (26415, 26915),
    (26511, 27011), (26512, 27012), (26513, 27013), (26514, 27014),
    (26515, 27015), (26611, 27111), (26612, 27112), (26613, 27113),
    (26614, 27114), (26615, 27115), (27314, 27814), (27411, 27911),
    (27412, 27912), (27413, 27913), (27414, 27914), (27415, 27915),
    (27511, 28011), (27512, 28012), (27513, 28013), (27514, 28014),
    (27515, 28015), (27611, 28111), (27612, 28112), (27613, 28113),
    (27614, 28114), (27615, 28115), (27711, 28211), (27712, 28212),
    (27713, 28213), (27714, 28214), (27715, 28215), (29211, 29611),
    (29212, 29612), (29213, 29613), (29214, 29614), (29215, 29615),
    (29311, 29711), (29312, 29712), (29313, 29713), (29314, 29714),
    (29315, 29715), (29411, 29811), (29412, 29812), (29413, 29813),
    (29414, 29814), (29415, 29815), (29511, 29911), (29512, 29912),
    (29513, 29913), (29514, 29914), (29515, 29915), (30215, 30815),
    (30311, 30911), (30312, 30912), (30313, 30913), (30314, 30914),
    (30315, 30915), (30411, 31011), (30412, 31012), (30413, 31013),
    (30414, 31014), (30415, 31015), (30511, 31111), (30512, 31112),
    (30513, 31113), (30514, 31114), (30515, 31115), (30611, 31211),
    (30612, 31212), (30613, 31213), (30614, 31214), (30615, 31215),
    (31713, 32413), (31811, 32511), (31812, 32512), (31813, 32513),
    (31814, 32514), (31815, 32515), (31911, 32611), (31912, 32612),
    (31913, 32613), (31914, 32614), (31915, 32615), (32111, 32811),
    (32112, 32812), (32113, 32813), (32114, 32814), (32115, 32815),
    (32211, 32911), (32212, 32912), (32213, 32913), (32214, 32914),
    (32215, 32915), (33012, 33512), (33111, 33611), (33112, 33612),
    (33113, 33613), (33114, 33614), (33115, 33615), (33211, 33711),
    (33212, 33712), (33213, 33713), (33214, 33714), (33215, 33715),
    (33311, 33811), (33312, 33812), (33313, 33813), (33314, 33814),
    (33315, 33815), (33411, 33911), (33412, 33912), (33413, 33913),
    (33414, 33914), (33415, 33915), (34311, 34911), (34411, 35011),
    (34412, 35012), (34413, 35013), (34414, 35014), (34415, 35015),
    (34611, 35211), (34612, 35212), (34613, 35213), (34614, 35214),
    (34615, 35215), (34711, 35311), (34712, 35312), (34713, 35313),
    (34714, 35314), (34715, 35315), (34811, 35411), (34812, 35412),
    (34813, 35413), (34814, 35414), (34815, 35415), (35611, 36211),
    (35711, 36311), (35712, 36312), (35713, 36313), (35714, 36314),
    (35715, 36315), (35811, 36411), (35812, 36412), (35813, 36413),
    (35814, 36414), (35815, 36415), (35911, 36511), (35912, 36512),
    (35913, 36513), (35914, 36514), (35915, 36515), (36011, 36611),
    (36012, 36612), (36013, 36613), (36014, 36614), (36015, 36615),
)


def build_equivalent_groups(monsters: Iterable[dict]) -> list[list[int]]:
    groups: dict[tuple, dict[int, int]] = defaultdict(dict)
    for row in monsters:
        group_id = row.get("skill_group_id")
        family_id = row.get("family_id")
        stats = tuple(row.get(key) for key in _STAT_KEYS)
        if (
            not row.get("obtainable") or row.get("homunculus")
            or type(group_id) is not int or group_id <= 0
            or type(family_id) is not int or family_id <= 0
            or row.get("element") not in {"Water", "Fire", "Wind", "Light", "Dark"}
            or row.get("awaken_level") != 1
            or any(type(value) is not int or value < 0 for value in stats)
        ):
            continue
        leader = row.get("leader_skill") or {}
        signature = (group_id, row["element"], row.get("natural_stars"), stats,
                     tuple(leader.get(key) for key in ("stat", "area", "amount", "element")))
        groups[signature][row["com2us_id"]] = family_id
    return sorted(sorted(ids) for ids in groups.values() if len(set(ids.values())) > 1)


def _lookup(groups: Iterable[list | tuple]) -> dict[int, tuple[int, ...]]:
    return {monster_id: tuple(group) for group in groups for monster_id in group}


_BUNDLED = _lookup(_BUNDLED_GROUPS)


@lru_cache(maxsize=8)
def _catalog_lookup(path: Path, version: tuple[int, int]) -> dict[int, tuple[int, ...]]:
    try:
        groups = decode_catalog(path.read_bytes()).get("equivalent_monsters")
    except (OSError, ValueError):
        return _BUNDLED
    if not isinstance(groups, list) or not groups:
        return _BUNDLED
    if any(not isinstance(group, list) or not 2 <= len(group) <= 16
           or any(type(mid) is not int or mid <= 0 for mid in group) for group in groups):
        return _BUNDLED
    return _lookup(groups)


def equivalent_monster_ids(data_dir: Path, monster_id: int) -> tuple[int, ...]:
    path = data_dir / "monster-catalog" / CATALOG_FILENAME
    try:
        stat = path.stat()
    except OSError:
        lookup = _BUNDLED
    else:
        lookup = _catalog_lookup(path, (stat.st_mtime_ns, stat.st_size))
    return lookup.get(monster_id, (monster_id,))
