from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from desktop_app.domain.models import AccountData, Unit, Rune, Artifact, Relic


def _coerce_root_payload(raw: Any) -> Dict[str, Any]:
    """Return a dict-like account payload or raise a clear validation error."""
    data = raw
    # Accept double-encoded JSON payloads from some export/share flows.
    for _ in range(2):
        if isinstance(data, dict):
            return data
        if isinstance(data, str):
            txt = data.strip()
            if not txt:
                break
            try:
                data = json.loads(txt)
                continue
            except Exception:
                break
        break
    raise ValueError("Ungueltiges Importformat: Erwartet wurde ein JSON-Objekt.")


def _safe_int(x: Any, default: int = 0) -> int:
    try:
        return int(x)
    except Exception:
        return default


def _unit_ids_by_position(rows: Any) -> List[int]:
    """Unit ids of [{"unit_id", "pos_id"}, ...] in slot order."""
    placed = [row for row in (rows or []) if isinstance(row, dict) and _safe_int(row.get("unit_id")) > 0]
    return [_safe_int(row["unit_id"]) for row in sorted(placed, key=lambda row: _safe_int(row.get("pos_id"), 999))]


def _safe_float(x: Any, default: float = 0.0) -> float:
    try:
        if isinstance(x, str):
            txt = x.strip().replace("%", "").replace(",", ".")
            return float(txt)
        return float(x)
    except Exception:
        return default


def _extract_artifact_score(a: Dict[str, Any]) -> float:
    candidates = [
        a.get("efficiency"),
        a.get("score"),
        a.get("efficiency_current"),
        a.get("efficiency_score"),
        a.get("current_efficiency"),
        a.get("artifact_efficiency"),
    ]
    for c in candidates:
        if isinstance(c, dict):
            nested = [
                c.get("current"),
                c.get("score"),
                c.get("value"),
                c.get("efficiency"),
            ]
            for n in nested:
                v = _safe_float(n, 0.0)
                if v > 0.0:
                    return v
            continue
        v = _safe_float(c, 0.0)
        if v > 0.0:
            return v
    return 0.0


_RUNE_CLASS_IDS = {1, 2, 3, 4, 5, 6, 11, 12, 13, 14, 15, 16}
_SKY_TRIBE_TOTEM_DECO_MASTER_ID = 6
_SKY_TRIBE_TOTEM_MAX_LEVEL = 20
_SKY_TRIBE_TOTEM_MAX_SPD_PCT = 15


def _parse_rune_origin_class(r: Dict[str, Any]) -> int:
    extra = _safe_int(r.get("extra"), 0)
    if extra in _RUNE_CLASS_IDS:
        return extra
    cls = _safe_int(r.get("class"), 0)
    return cls if cls in _RUNE_CLASS_IDS else 0


def _sky_tribe_totem_spd_pct_from_level(level: int) -> int:
    lvl = max(0, min(int(level or 0), _SKY_TRIBE_TOTEM_MAX_LEVEL))
    return int(lvl * _SKY_TRIBE_TOTEM_MAX_SPD_PCT / _SKY_TRIBE_TOTEM_MAX_LEVEL)


def _extract_sky_tribe_totem_level(data: Dict[str, Any]) -> int:
    for deco in (data.get("deco_list") or []):
        if not isinstance(deco, dict):
            continue
        if _safe_int(deco.get("master_id")) != _SKY_TRIBE_TOTEM_DECO_MASTER_ID:
            continue
        return max(0, _safe_int(deco.get("level"), 0))
    return 0


def _extract_craft_stuff_entries(data: Dict[str, Any]) -> tuple[list[Any], bool]:
    """Return craft entries and whether craft data was explicitly present.

    Some export variants place the craft inventory under alternative keys or
    nested account objects. We treat any explicit key presence as "imported",
    even when the list is empty.
    """
    candidate_nodes: list[Any] = [data]
    for key in ("wizard_info", "wizard", "user", "account", "account_info", "summoner"):
        node = data.get(key)
        if isinstance(node, dict):
            candidate_nodes.append(node)

    craft_keys = (
        "craft_stuff",
        "craft_stuff_list",
        "craft_item_list",
        "craft_items",
        "rune_craft_item_list",
    )
    for node in candidate_nodes:
        if not isinstance(node, dict):
            continue
        for key in craft_keys:
            if key not in node:
                continue
            raw = node.get(key)
            if isinstance(raw, list):
                return raw, True
            if isinstance(raw, dict):
                # Accept map-form payloads: {item_id: qty}
                mapped = [{"id": k, "quantity": v} for k, v in raw.items()]
                return mapped, True
            return [], True

    return [], False


def _parse_artifact(a: Dict[str, Any], occupied_id_override: int | None = None) -> Artifact | None:
    art_id = _safe_int(a.get("artifact_id") or a.get("rid"))
    if art_id == 0:
        return None
    occ = occupied_id_override if occupied_id_override is not None else _safe_int(a.get("occupied_id", 0))
    raw_pri = a.get("pri_effect") or []
    raw_sec = a.get("sec_effects") or []
    original_rank = _safe_int(
        a.get("natural_rank")
        or a.get("original_rank")
        or a.get("orig_rank")
        or 0
    )
    # Vorberechneter Score aus dem Export (Format variiert je nach Tool)
    json_score = _extract_artifact_score(a)
    return Artifact(
        artifact_id=art_id,
        occupied_id=occ,
        slot=_safe_int(a.get("slot")),
        type_=_safe_int(a.get("type") or a.get("artifact_type")),
        # Type artifacts carry their archetype (1 attack .. 4 support) in unit_style, not attribute.
        attribute=_safe_int(a.get("attribute")) or _safe_int(a.get("unit_style")),
        rank=_safe_int(a.get("rank")),
        level=_safe_int(a.get("level")),
        original_rank=original_rank,
        pri_effect=tuple(raw_pri) if raw_pri else (),
        sec_effects=[list(s) for s in raw_sec],
        json_score=json_score,
    )


def _parse_relic(r: Dict[str, Any]) -> Relic | None:
    """Parst einen Relic-Eintrag aus dem SW JSON-Export.

    Struktur (v9.1.8):
      {
        "rid": <int>,
        "type": <unique_property_id>,
        "upgrade_curr": <level 0..15>,
        "durability": <0..3>,
        "locked": 0|1,
        "pri_effect": [main_stat_id, value],
            main_stat_id: 100=HP%, 101=ATK%, 102=DEF%
        "sec_effect": [unique_property_id, threshold, amount_pct],
        "source": <int>,
      }
    """
    rid = _safe_int(r.get("rid") or r.get("relic_id"))
    if rid == 0:
        return None
    pri = r.get("pri_effect") or []
    sec = r.get("sec_effect") or []
    main_type = _safe_int(pri[0]) if len(pri) > 0 else 0
    try:
        main_value = float(pri[1]) if len(pri) > 1 else 0.0
    except (TypeError, ValueError):
        main_value = 0.0
    unique_id = _safe_int(r.get("type"))
    if unique_id == 0 and len(sec) > 0:
        unique_id = _safe_int(sec[0])
    try:
        unique_value = float(sec[1]) if len(sec) > 1 else 0.0
    except (TypeError, ValueError):
        unique_value = 0.0
    unique_amount = _safe_int(sec[2]) if len(sec) > 2 else 0
    return Relic(
        relic_id=rid,
        main_property_type=main_type,
        main_property_value=main_value,
        unique_property_id=unique_id,
        unique_property_value=unique_value,
        unique_property_amount=unique_amount,
        level=_safe_int(r.get("upgrade_curr", 0)),
        durability=_safe_int(r.get("durability", 3)),
        source=_safe_int(r.get("source", 0)),
        locked=bool(r.get("locked", 0)),
    )


def load_account_json(path: str | Path) -> AccountData:
    """
    Lädt einen Summoners-War-JSON-Export und normalisiert
    Units, Runen, Artefakte und Guild-Siege-Listen.
    """
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
    return _normalize_account_data(_coerce_root_payload(data))


def load_account_from_data(raw_data: Dict[str, Any] | str) -> AccountData:
    """
    Normalisiert bereits eingelesene JSON-Daten (z.B. Snapshots).
    """
    return _normalize_account_data(_coerce_root_payload(raw_data))


def _normalize_account_data(data: Dict[str, Any]) -> AccountData:
    acc = AccountData(server_id=max(0, _safe_int(data.get("this_server_id"))))
    acc.sky_tribe_totem_level = _extract_sky_tribe_totem_level(data)
    acc.sky_tribe_totem_spd_pct = _sky_tribe_totem_spd_pct_from_level(acc.sky_tribe_totem_level)

    # Parse skill_master_list: maps skill_id → max_level and icon_filename
    for sm in (data.get("skill_master_list") or []):
        if not isinstance(sm, dict):
            continue
        skill_id = _safe_int(sm.get("master_id"))
        if skill_id == 0:
            continue
        acc.skill_max_levels[skill_id] = max(1, _safe_int(sm.get("max_level"), 1))
        icon = str(sm.get("icon_filename") or "").strip()
        if icon:
            acc.skill_icons[skill_id] = icon

    # relic_id -> set of unit_ids that have this relic engraved
    relic_engraved: Dict[int, set] = {}

    # Some exports split owned units between the active box and monster storage.
    # We need both sources so stored monsters (e.g. Shi Hou) appear in the UI.
    unit_sources = [
        data.get("unit_list", []) or [],
        data.get("unit_storage_normal_list", []) or [],
    ]
    for units in unit_sources:
        if not isinstance(units, list):
            continue
        for u in units:
            if not isinstance(u, dict):
                continue
            unit_id = _safe_int(u.get("unit_id"))
            unit_master_id = _safe_int(u.get("unit_master_id"))
            if unit_id == 0 or unit_master_id == 0:
                continue

            raw_skills = u.get("skills") or []
            parsed_skills: Tuple[Tuple[int, int], ...] = tuple(
                (int(s[0]), int(s[1]))
                for s in raw_skills
                if isinstance(s, (list, tuple)) and len(s) >= 2
            )
            unit = Unit(
                unit_id=unit_id,
                unit_master_id=unit_master_id,
                attribute=_safe_int(u.get("attribute")),
                unit_level=_safe_int(u.get("unit_level")),
                unit_class=_safe_int(u.get("class")),
                base_con=_safe_int(u.get("con")),
                base_atk=_safe_int(u.get("atk")),
                base_def=_safe_int(u.get("def")),
                base_spd=_safe_int(u.get("spd")),
                base_res=_safe_int(u.get("resist")),
                base_acc=_safe_int(u.get("accuracy")),
                crit_rate=_safe_int(u.get("critical_rate")),
                crit_dmg=_safe_int(u.get("critical_damage")),
                skills=parsed_skills,
            )
            acc.units_by_id[unit_id] = unit

            for r in (u.get("runes") or []):
                if not isinstance(r, dict):
                    continue
                rune_id = _safe_int(r.get("rune_id"))
                if rune_id == 0:
                    continue
                try:
                    rune = Rune(
                        rune_id=rune_id,
                        slot_no=_safe_int(r.get("slot_no")),
                        set_id=_safe_int(r.get("set_id")),
                        rank=_safe_int(r.get("rank")),
                        rune_class=_safe_int(r.get("class")),
                        upgrade_curr=_safe_int(r.get("upgrade_curr")),
                        pri_eff=tuple(r.get("pri_eff") or [0, 0]),
                        prefix_eff=tuple(r.get("prefix_eff") or [0, 0]),
                        sec_eff=[tuple(x) for x in (r.get("sec_eff") or [])],
                        occupied_type=_safe_int(r.get("occupied_type")),
                        occupied_id=_safe_int(r.get("occupied_id")) or int(unit_id),
                        origin_class=_parse_rune_origin_class(r),
                    )
                    acc.runes.append(rune)
                except Exception:
                    continue

            for a in (u.get("artifacts") or []):
                if not isinstance(a, dict):
                    continue
                try:
                    art = _parse_artifact(a)
                    if art and art.slot in (1, 2):
                        acc.artifacts.append(art)
                except Exception:
                    continue

            for rl in (u.get("relics") or []):
                if not isinstance(rl, dict):
                    continue
                rid = _safe_int(rl.get("rid") or rl.get("relic_id"))
                if rid > 0:
                    relic_engraved.setdefault(rid, set()).add(unit_id)
                    unit_relic = _parse_relic(rl)
                    if unit_relic:
                        acc.unit_relics[unit_id] = unit_relic

    for r in (data.get("runes") or []):
        if not isinstance(r, dict):
            continue
        rune_id = _safe_int(r.get("rune_id"))
        if rune_id == 0:
            continue
        try:
            rune = Rune(
                rune_id=rune_id,
                slot_no=_safe_int(r.get("slot_no")),
                set_id=_safe_int(r.get("set_id")),
                rank=_safe_int(r.get("rank")),
                rune_class=_safe_int(r.get("class")),
                upgrade_curr=_safe_int(r.get("upgrade_curr")),
                pri_eff=tuple(r.get("pri_eff") or [0, 0]),
                prefix_eff=tuple(r.get("prefix_eff") or [0, 0]),
                sec_eff=[tuple(x) for x in (r.get("sec_eff") or [])],
                occupied_type=_safe_int(r.get("occupied_type")),
                occupied_id=_safe_int(r.get("occupied_id")),
                origin_class=_parse_rune_origin_class(r),
            )
            acc.runes.append(rune)
        except Exception:
            continue

    runes_by_id: Dict[int, Rune] = {}
    for ru in acc.runes:
        prev = runes_by_id.get(ru.rune_id)
        if prev is None:
            runes_by_id[ru.rune_id] = ru
        else:
            if len(ru.sec_eff or []) > len(prev.sec_eff or []):
                runes_by_id[ru.rune_id] = ru
            elif prev.upgrade_curr == 0 and ru.upgrade_curr != 0:
                runes_by_id[ru.rune_id] = ru
    acc.runes = list(runes_by_id.values())

    # Start with fully populated artifacts parsed from unit_list[*].artifacts.
    # Some exports do not provide a top-level "artifacts" list, so we must
    # preserve unit-level data and only enrich/override occupied mapping later.
    full_arts_by_id: Dict[int, Artifact] = {int(a.artifact_id): a for a in acc.artifacts}
    for a in (data.get("artifacts") or []):
        if not isinstance(a, dict):
            continue
        try:
            art = _parse_artifact(a)
            if not art:
                continue
            prev = full_arts_by_id.get(int(art.artifact_id))
            if prev is None:
                full_arts_by_id[art.artifact_id] = art
                continue

            full_arts_by_id[art.artifact_id] = Artifact(
                artifact_id=prev.artifact_id,
                occupied_id=int(art.occupied_id or 0) if int(art.occupied_id or 0) > 0 else prev.occupied_id,
                slot=int(art.slot or 0) if int(art.slot or 0) in (1, 2) else prev.slot,
                type_=int(art.type_ or 0) if int(art.type_ or 0) in (1, 2) else prev.type_,
                attribute=int(art.attribute or 0) if int(art.attribute or 0) > 0 else prev.attribute,
                rank=int(art.rank or 0) if int(art.rank or 0) > 0 else prev.rank,
                level=int(art.level or 0) if int(art.level or 0) > 0 else prev.level,
                original_rank=int(art.original_rank or 0) if int(art.original_rank or 0) > 0 else prev.original_rank,
                pri_effect=art.pri_effect if art.pri_effect and len(art.pri_effect) >= 2 else prev.pri_effect,
                sec_effects=art.sec_effects if len(art.sec_effects or []) >= len(prev.sec_effects or []) else prev.sec_effects,
                json_score=float(art.json_score or 0.0) if float(art.json_score or 0.0) > 0.0 else prev.json_score,
            )
        except Exception:
            continue

    equip_lists: List[List[dict]] = []
    # Canonical occupied_id for account artifacts should reflect normal/PVE equip state.
    # RTA equip (world_arena_artifact_equip_list) is tracked separately in acc.rta_artifact_equip
    # and must not overwrite the artifact overview assignment, otherwise units can appear with
    # multiple slot-1/slot-2 artifacts at the same time in the general artifact table.
    if data.get("artifact_equip_list"):
        equip_lists.append(data.get("artifact_equip_list") or [])

    for eq_list in equip_lists:
        if not isinstance(eq_list, list):
            continue
        for e in eq_list:
            if not isinstance(e, dict):
                continue
            art_id = _safe_int(e.get("artifact_id"))
            if art_id == 0:
                continue
            try:
                occupied_id = _safe_int(e.get("occupied_id", 0))
                slot = _safe_int(e.get("slot"))
                type_ = _safe_int(e.get("artifact_type") or e.get("type"))
                if art_id in full_arts_by_id:
                    prev = full_arts_by_id[art_id]
                    full_arts_by_id[art_id] = Artifact(
                        artifact_id=prev.artifact_id,
                        occupied_id=occupied_id,
                        slot=slot if slot else prev.slot,
                        type_=type_ if type_ else prev.type_,
                        attribute=prev.attribute,
                        rank=prev.rank,
                        level=prev.level,
                        original_rank=prev.original_rank,
                        pri_effect=prev.pri_effect,
                        sec_effects=prev.sec_effects,
                        json_score=prev.json_score,
                    )
                else:
                    full_arts_by_id[art_id] = Artifact(
                        artifact_id=art_id,
                        occupied_id=occupied_id,
                        slot=slot,
                        type_=type_,
                        attribute=0,
                        rank=0,
                        level=0,
                        original_rank=0,
                    )
            except Exception:
                continue

    acc.artifacts = list(full_arts_by_id.values())

    # ── Relics ──────────────────────────────────────────────────
    # Top-level "relics" list enthält alle besessenen Relics. Engravings
    # werden aus unit_list[*].relics abgeleitet (s. relic_engraved oben).
    relics_by_id: Dict[int, Relic] = {}
    for r in (data.get("relics") or data.get("rune_relic_list") or data.get("relic_list") or []):
        if not isinstance(r, dict):
            continue
        try:
            relic = _parse_relic(r)
            if relic:
                relics_by_id[relic.relic_id] = relic
        except Exception:
            continue

    # Fallback: falls ein Relic nur auf einer Unit auftaucht aber nicht in der
    # top-level Liste, trotzdem aufnehmen.
    if relic_engraved:
        for units in unit_sources:
            if not isinstance(units, list):
                continue
            for u in units:
                if not isinstance(u, dict):
                    continue
                for rl in (u.get("relics") or []):
                    if not isinstance(rl, dict):
                        continue
                    rid = _safe_int(rl.get("rid") or rl.get("relic_id"))
                    if rid <= 0 or rid in relics_by_id:
                        continue
                    try:
                        relic = _parse_relic(rl)
                        if relic:
                            relics_by_id[relic.relic_id] = relic
                    except Exception:
                        continue

    # Engravings in die Relic-Objekte mergen (sortierte, deduplizierte unit_ids).
    acc.relics = []
    for rid, relic in relics_by_id.items():
        engraved = tuple(sorted(relic_engraved.get(rid, set())))
        if engraved:
            relic = Relic(
                relic_id=relic.relic_id,
                main_property_type=relic.main_property_type,
                main_property_value=relic.main_property_value,
                unique_property_id=relic.unique_property_id,
                unique_property_value=relic.unique_property_value,
                unique_property_amount=relic.unique_property_amount,
                level=relic.level,
                durability=relic.durability,
                source=relic.source,
                locked=relic.locked,
                engraved_units=engraved,
            )
        acc.relics.append(relic)

    # ── Enchanted gem inventory (craft_stuff) ────────────────────
    # craft_stuff is a list of {"id": N, "quantity": M} objects in the SW JSON.
    # Each id corresponds to a crafting material; enchanted gems have IDs in a
    # specific range.  We store all entries so the UI can look up gem counts.
    raw_craft, craft_present = _extract_craft_stuff_entries(data)
    if craft_present:
        acc.craft_stuff_imported = True
        for item in (raw_craft or []):
            if not isinstance(item, dict):
                continue
            item_id = _safe_int(
                item.get("id")
                or item.get("craft_type_id")
                or item.get("item_id")
                or item.get("type_id")
                or item.get("stuff_id")
                or 0
            )
            qty = _safe_int(
                item.get("quantity")
                or item.get("quantity_num")
                or item.get("count")
                or item.get("amount")
                or item.get("num")
                or 0
            )
            if item_id > 0 and qty > 0:
                acc.craft_stuff[item_id] = acc.craft_stuff.get(item_id, 0) + qty

    for item in data.get("rune_craft_item_list") or []:
        if isinstance(item, dict) and _safe_int(item.get("amount")) > 0:
            key = (_safe_int(item.get("craft_type")), _safe_int(item.get("craft_type_id")))
            acc.rune_stones[key] = acc.rune_stones.get(key, 0) + _safe_int(item.get("amount"))

    acc.locked_rune_ids = {_safe_int(x.get("rune_id")) for x in data.get("rune_lock_list") or [] if isinstance(x, dict)}

    siege_def_raw = list(data.get("guildsiege_defense_unit_list") or [])
    if not siege_def_raw:
        # Newer exports (since ~11/2026): per-deck list instead of flat unit list.
        decks = [d for d in (data.get("guildsiege_defense_deck_unit_list") or []) if isinstance(d, dict)]
        for deck in sorted(decks, key=lambda d: _safe_int(d.get("deck_id"))):
            siege_def_raw.extend(deck.get("unit_id_list") or [])
    acc.guildsiege_defense_unit_list = [
        _safe_int(x) for x in siege_def_raw
        if _safe_int(x) != 0
    ]

    # Classic Arena defense team
    # Prefer defense_deck_info (normal arena deck); server_arena_* can point to
    # interserver/special context depending on snapshot source.
    arena_def_from_deck = [
        _safe_int(x)
        for x in ((data.get("defense_deck_info") or {}).get("unit_id_list") or [])
        if _safe_int(x) > 0
    ]
    arena_def_from_server = _unit_ids_by_position(data.get("server_arena_defense_unit_list"))
    acc.arena_defense_unit_list = (arena_def_from_deck or arena_def_from_server)[:4]
    acc.server_arena_defense_unit_list = _unit_ids_by_position(
        (data.get("server_arena_defense_deck_info") or {}).get("unit_id_list")
    )[:4]

    # Classic Arena deck presets (deck_type=1, 4 units)
    arena_deck_teams: List[List[int]] = []
    for d in (data.get("deck_list") or []):
        if not isinstance(d, dict):
            continue
        if _safe_int(d.get("deck_type")) != 1:
            continue
        unit_ids = [_safe_int(x) for x in (d.get("unit_id_list") or []) if _safe_int(x) > 0][:4]
        if len(unit_ids) != 4:
            continue
        arena_deck_teams.append(unit_ids)
    acc.arena_deck_teams = arena_deck_teams

    def _add_mode_runes(target: Dict[int, List[int]], unit_id: int, rune_ids: List[Any]) -> None:
        uid = _safe_int(unit_id)
        if uid <= 0:
            return
        out = target.setdefault(int(uid), [])
        for raw_rid in rune_ids or []:
            rid = _safe_int(raw_rid)
            if rid > 0 and rid not in out:
                out.append(int(rid))

    def _add_mode_artifacts(target: Dict[int, List[int]], unit_id: int, artifact_ids: List[Any]) -> None:
        uid = _safe_int(unit_id)
        if uid <= 0:
            return
        out = target.setdefault(int(uid), [])
        for raw_aid in artifact_ids or []:
            aid = _safe_int(raw_aid)
            if aid > 0 and aid not in out:
                out.append(int(aid))

    # ── mode-specific rune equipment ──────────────────────────
    # Guild/Siege: equip_info_list[*].rune_equip_list + artifact_equip_list
    for equip_info in (data.get("equip_info_list") or []):
        if not isinstance(equip_info, dict):
            continue
        for entry in (equip_info.get("rune_equip_list") or []):
            if not isinstance(entry, dict):
                continue
            rid = _safe_int(entry.get("rune_id"))
            uid = _safe_int(entry.get("occupied_id"))
            if rid and uid:
                acc.guild_rune_equip.setdefault(uid, []).append(rid)
        for entry in (equip_info.get("artifact_equip_list") or []):
            if not isinstance(entry, dict):
                continue
            art_id = _safe_int(entry.get("artifact_id"))
            uid = _safe_int(entry.get("occupied_id"))
            if not (art_id and uid):
                continue
            acc.guild_artifact_equip.setdefault(uid, []).append(art_id)
            if art_id in full_arts_by_id:
                continue
            slot = _safe_int(entry.get("slot"))
            type_ = _safe_int(entry.get("artifact_type") or entry.get("type"))
            full_arts_by_id[art_id] = Artifact(
                artifact_id=art_id,
                occupied_id=0,
                slot=slot if slot in (1, 2) else 0,
                type_=type_ if type_ in (1, 2) else 0,
                attribute=0,
                rank=0,
                level=0,
                original_rank=0,
            )

    # Guild/Siege: newer exports store defense deck equipment by deck id.
    for deck in (data.get("guildsiege_defense_deck_equip_list") or {}).values():
        if not isinstance(deck, dict):
            continue
        for entry in (deck.get("equip") or []):
            if not isinstance(entry, dict):
                continue
            uid = _safe_int(entry.get("unit_id"))
            _add_mode_runes(acc.guild_rune_equip, uid, list(entry.get("rune_id_list") or []))
            _add_mode_artifacts(acc.guild_artifact_equip, uid, list(entry.get("artifact_id_list") or []))

    # Classic Arena: deck_type=1 deck presets can carry their own equip snapshots.
    # If a unit appears in multiple Arena decks, keep the first imported set for
    # the simple per-unit arena equipment view.
    for deck in (data.get("deck_list") or []):
        if not isinstance(deck, dict):
            continue
        if _safe_int(deck.get("deck_type")) != 1:
            continue
        for entry in (deck.get("equip") or []):
            if not isinstance(entry, dict):
                continue
            uid = _safe_int(entry.get("unit_id"))
            if uid <= 0:
                continue
            if uid not in acc.arena_rune_equip:
                _add_mode_runes(acc.arena_rune_equip, uid, list(entry.get("rune_id_list") or []))
            if uid not in acc.arena_artifact_equip:
                _add_mode_artifacts(acc.arena_artifact_equip, uid, list(entry.get("artifact_id_list") or []))

    # Every saved deck with the equipment stored for it.
    decks = {f"deck_{_safe_int(d.get('deck_type'))}_{_safe_int(d.get('deck_seq'))}": d
             for d in (data.get("deck_list") or []) if isinstance(d, dict)}
    decks["arena_def"], decks["server_def"] = data.get("defense_deck_info"), data.get("server_arena_defense_deck_info")
    for key, deck in decks.items():
        runes_of: Dict[int, List[int]] = {}
        artifacts_of: Dict[int, List[int]] = {}
        for entry in ((deck or {}).get("equip") or []):
            if isinstance(entry, dict):
                uid = _safe_int(entry.get("unit_id"))
                _add_mode_runes(runes_of, uid, list(entry.get("rune_id_list") or []))
                _add_mode_artifacts(artifacts_of, uid, list(entry.get("artifact_id_list") or []))
        if any(runes_of.values()):
            acc.deck_equip[key] = (runes_of, artifacts_of)

    # RTA: world_arena_rune_equip_list
    for entry in (data.get("world_arena_rune_equip_list") or []):
        if not isinstance(entry, dict):
            continue
        rid = _safe_int(entry.get("rune_id"))
        uid = _safe_int(entry.get("occupied_id"))
        if rid and uid:
            acc.rta_rune_equip.setdefault(uid, []).append(rid)

    # RTA: world_arena_artifact_equip_list
    for entry in (data.get("world_arena_artifact_equip_list") or []):
        if not isinstance(entry, dict):
            continue
        art_id = _safe_int(entry.get("artifact_id"))
        uid = _safe_int(entry.get("occupied_id"))
        if art_id and uid:
            acc.rta_artifact_equip.setdefault(uid, []).append(art_id)

    # RTA monster picks: favorite_unit_list type 1 holds them in up to two id lists.
    for entry in (data.get("favorite_unit_list") or []):
        if isinstance(entry, dict) and _safe_int(entry.get("type")) == 1:
            for id_list in (entry.get("unit_id_list") or []):
                for uid in (id_list if isinstance(id_list, list) else []):
                    uid = _safe_int(uid)
                    if uid and uid not in acc.rta_favorite_unit_ids:
                        acc.rta_favorite_unit_ids.append(uid)

    for entry in (data.get("deck_list") or []):
        if not isinstance(entry, dict):
            continue
        ids = [uid for uid in (_safe_int(u) for u in (entry.get("unit_id_list") or [])) if uid]
        if ids:
            acc.attack_decks.setdefault(_safe_int(entry.get("deck_type")), []).append((_safe_int(entry.get("deck_seq")), ids))
    for decks in acc.attack_decks.values():
        decks.sort()

    # Keep account artifact table in sync with IDs seen in mode-specific equip lists.
    acc.artifacts = list(full_arts_by_id.values())

    return acc
