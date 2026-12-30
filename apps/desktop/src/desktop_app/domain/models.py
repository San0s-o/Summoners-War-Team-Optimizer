from __future__ import annotations
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Set, Tuple

from desktop_app.domain.presets import SET_SIZES, SET_STAT_BONUS, TEAM_SET_BONUS

@dataclass(frozen=True)
class Unit:
    unit_id: int
    unit_master_id: int
    attribute: int
    unit_level: int
    unit_class: int
    base_con: int
    base_atk: int
    base_def: int
    base_spd: int
    base_res: int
    base_acc: int
    crit_rate: int
    crit_dmg: int
    # Tuple of (skill_id, current_level) pairs; empty when not imported
    skills: Tuple[Tuple[int, int], ...] = ()

@dataclass(frozen=True)
class Rune:
    rune_id: int
    slot_no: int
    set_id: int
    rank: int
    rune_class: int
    upgrade_curr: int
    pri_eff: Tuple[int, int]
    prefix_eff: Tuple[int, int]
    sec_eff: List[Tuple[int, int, int, int]]
    occupied_type: int
    occupied_id: int
    origin_class: int = 0

@dataclass(frozen=True)
class Artifact:
    artifact_id: int          # rid oder artifact_id
    occupied_id: int
    slot: int                 # 1 = left, 2 = right
    type_: int                # 1/2 (bei rid-Objekten heißt es "type"; bei summary "artifact_type")
    attribute: int            # 0..5, bei summary ggf. nicht vorhanden -> 0
    rank: int                 # aktuelle Qualität (kann durch Upgrades steigen)
    level: int                # bei summary ggf. 0
    original_rank: int = 0    # Ausgangsqualität (natural_rank aus Export)
    pri_effect: Tuple[int, ...] = ()          # [effect_id, value, ...]
    sec_effects: List[List] = field(default_factory=list)  # [[eff_id, value, upgrades, ...], ...]
    json_score: float = 0.0   # Vorberechneter Score aus dem JSON-Export (0.0 = nicht vorhanden)

# Relic ids, checked against swcalc.cz (2026-12) and real exports.
# pri_effect[0] -> stat raised by main_property_value percent of the base stat
RELIC_MAIN_STAT: Dict[int, str] = {100: "HP", 101: "ATK", 102: "DEF"}
# unique_property_id -> (group, boosted effect, stat that scales it)
RELIC_UNIQUE: Dict[int, Tuple[str, str, str]] = {
    1: ("conquest", "DMG", "ATK"), 2: ("conquest", "DMG", "DEF"), 3: ("conquest", "DMG", "HP"),
    4: ("resolute", "DMG_TAKEN", "ATK"), 5: ("resolute", "DMG_TAKEN", "DEF"), 6: ("resolute", "DMG_TAKEN", "HP"),
    7: ("valiant", "ATK", "SPD"), 8: ("valiant", "ATK", "DEF"), 9: ("valiant", "ATK", "HP"),
    10: ("timeless", "DEF", "ATK"), 11: ("timeless", "DEF", "SPD"), 12: ("timeless", "DEF", "HP"),
    13: ("primal", "HP", "ATK"), 14: ("primal", "HP", "SPD"), 15: ("primal", "HP", "DEF"),
    16: ("restore", "HEAL", "HP"),
}


@dataclass(frozen=True)
class Relic:
    relic_id: int                    # pri "rid" im JSON-Export
    main_property_type: int          # pri_effect[0]: 100=HP%, 101=ATK%, 102=DEF%
    main_property_value: float       # pri_effect[1]
    unique_property_id: int          # "type" bzw. sec_effect[0] (1..16, s. RELIC_UNIQUE)
    unique_property_value: float     # sec_effect[1]: Schwelle ("je N SPD")
    unique_property_amount: int = 0  # sec_effect[2]: Bonus in % je Schwelle
    level: int = 0                   # upgrade_curr 0..15
    durability: int = 3              # 3 = voll, 0 = erschöpft
    source: int = 0                  # Herkunft (z.B. 10001/10002)
    locked: bool = False
    # unit_ids auf denen das Relic graviert ist (abgeleitet aus unit_list[*].relics)
    engraved_units: Tuple[int, ...] = ()

    @property
    def main_stat(self) -> str:
        return RELIC_MAIN_STAT.get(int(self.main_property_type or 0), "")

    @property
    def tier(self) -> str:
        """Quality frame shown in game; it rises every 3 levels."""
        return ("normal", "magic", "rare", "hero", "legend")[min(4, max(0, int(self.level or 0)) // 3)]

    @property
    def group(self) -> str:
        return RELIC_UNIQUE.get(int(self.unique_property_id or 0), ("", "", ""))[0]

    def unique_bonus_pct(self, stats: Dict[str, int]) -> int:
        """Bonus of the unique property at battle start for the given final stats."""
        # ponytail: no in-game cap known; add one here if Com2uS documents it
        _group, _effect, per_stat = RELIC_UNIQUE.get(int(self.unique_property_id or 0), ("", "", ""))
        threshold = int(self.unique_property_value or 0)
        if not per_stat or threshold <= 0:
            return 0
        return int(self.unique_property_amount or 0) * (int(stats.get(per_stat, 0)) // threshold)

    def unique_stat_bonus(self, base: Dict[str, int], stats: Dict[str, int]) -> Dict[str, int]:
        """Flat stat the unique property adds at battle start (HP/ATK/DEF effects only): pct of the base stat."""
        effect = RELIC_UNIQUE.get(int(self.unique_property_id or 0), ("", "", ""))[1]
        if effect not in ("HP", "ATK", "DEF"):
            return {}
        return {effect: int(base.get(effect, 0)) * self.unique_bonus_pct(stats) // 100}

@dataclass
class AccountData:
    # In-memory normalized store
    units_by_id: Dict[int, Unit] = field(default_factory=dict)
    runes: List[Rune] = field(default_factory=list)
    artifacts: List[Artifact] = field(default_factory=list)
    relics: List[Relic] = field(default_factory=list)
    # unit_id -> its engraved relic (the unit's own copy from unit_list[*].relics)
    unit_relics: Dict[int, Relic] = field(default_factory=dict)
    server_id: int = field(default=0, kw_only=True)

    # Raw defense lists
    guildsiege_defense_unit_list: List[int] = field(default_factory=list)
    arena_defense_unit_list: List[int] = field(default_factory=list)
    # deck_list entries for classic arena loadout/decks (deck_type=1)
    arena_deck_teams: List[List[int]] = field(default_factory=list)
    # Sky Tribe Totem (SPD building) extracted from account JSON.
    sky_tribe_totem_level: int = 0
    sky_tribe_totem_spd_pct: int = 0

    # Enchanted gem inventory: craft_stuff_id → quantity
    # Populated from the "craft_stuff" list in the SW JSON export (if present).
    # None means craft_stuff was not included in this JSON export at all;
    # an empty dict means it was included but the player owns 0 gems.
    craft_stuff: Dict[int, int] = field(default_factory=dict)
    craft_stuff_imported: bool = False   # True once craft_stuff was parsed from JSON
    # Gems and grindstones in stock: (craft_type, craft_type_id) -> amount. Both kinds share their craft_type_ids.
    rune_stones: Dict[Tuple[int, int], int] = field(default_factory=dict)
    locked_rune_ids: Set[int] = field(default_factory=set)

    # Skill master list: skill_id → max_level / icon_filename (no extension)
    skill_max_levels: Dict[int, int] = field(default_factory=dict)
    skill_icons: Dict[int, str] = field(default_factory=dict)

    # Mode-specific rune equipment: unit_id -> [rune_id, ...]
    # These come from equip_info_list (siege/guild) and world_arena_rune_equip_list (RTA)
    guild_rune_equip: Dict[int, List[int]] = field(default_factory=dict)
    arena_rune_equip: Dict[int, List[int]] = field(default_factory=dict)
    rta_rune_equip: Dict[int, List[int]] = field(default_factory=dict)
    # Monsters picked for RTA in game ("Monster n/120"): favorite_unit_list type 1.
    rta_favorite_unit_ids: List[int] = field(default_factory=list)
    # Saved in-game attack decks: deck_type (1 Arena, 22 Siege, 2 WGB, ...) -> [(deck number, unit ids)]
    attack_decks: Dict[int, List[Tuple[int, List[int]]]] = field(default_factory=dict)
    # Interserver Arena defense, separate from the classic arena_defense_unit_list
    server_arena_defense_unit_list: List[int] = field(default_factory=list)
    # Siege/Guild artifact equipment: unit_id -> [artifact_id, ...]
    guild_artifact_equip: Dict[int, List[int]] = field(default_factory=dict)
    # Classic Arena artifact equipment: unit_id -> [artifact_id, ...]
    arena_artifact_equip: Dict[int, List[int]] = field(default_factory=dict)
    # RTA artifact equipment: unit_id -> [artifact_id, ...]
    rta_artifact_equip: Dict[int, List[int]] = field(default_factory=dict)
    # Equipment saved with each in-game deck: "deck_<type>_<number>", "arena_def", "server_def" -> (unit -> rune ids,
    # unit -> artifact ids). The same runes sit on other monsters from deck to deck. Relics stay with the monster.
    deck_equip: Dict[str, Tuple[Dict[int, List[int]], Dict[int, List[int]]]] = field(default_factory=dict)

    def siege_def_teams(self) -> List[List[int]]:
        ids = self.guildsiege_defense_unit_list
        # Group into chunks of 3 (4 defs typical, but we don't assume count)
        return [ids[i:i+3] for i in range(0, len(ids), 3) if ids[i:i+3]]

    def arena_def_team(self) -> List[int]:
        return [int(uid) for uid in (self.arena_defense_unit_list or []) if int(uid or 0) > 0][:4]

    def arena_offense_decks(self, limit: int = 12, exclude_current_defense: bool = True) -> List[List[int]]:
        out: List[List[int]] = []
        defense_set = set(self.arena_def_team())
        for team in (self.arena_deck_teams or []):
            ids = [int(uid) for uid in (team or []) if int(uid or 0) > 0][:4]
            if len(ids) != 4:
                continue
            if exclude_current_defense and defense_set and set(ids) == defense_set:
                continue
            out.append(ids)
            if len(out) >= int(max(1, int(limit or 1))):
                break
        return out

    def rta_active_unit_ids(self) -> List[int]:
        """The monsters picked for RTA in game; exports without that list: all fully RTA-equipped units."""
        if self.rta_favorite_unit_ids:
            return [uid for uid in self.rta_favorite_unit_ids if uid in self.units_by_id]
        result = []
        for uid in self.rta_rune_equip:
            if len(self.rta_rune_equip[uid]) >= 6:
                if len(self.rta_artifact_equip.get(uid, [])) >= 2:
                    result.append(uid)
        return result

    def relic_stat_pct(self, unit_id: int) -> Dict[str, int]:
        """{"HP"|"ATK"|"DEF": percent} from the main property of the unit's engraved relic."""
        relic = self.unit_relics.get(int(unit_id))
        if relic is None or not relic.main_stat:
            return {}
        return {relic.main_stat: int(relic.main_property_value or 0)}

    def runes_by_id(self) -> Dict[int, Rune]:
        """Fast lookup: rune_id -> Rune."""
        return {r.rune_id: r for r in self.runes}

    def rune_equip_for_mode(self, mode: str) -> Dict[int, List[int]]:
        """unit_id -> rune ids of the mode's deck: "siege"/"guild", "arena", "rta", a deck_equip key; {} for PvE."""
        key = str(mode or "").strip().lower()
        if key in self.deck_equip:
            return self.deck_equip[key][0]
        if key in ("siege", "guild"):
            return self.guild_rune_equip
        if key == "arena":
            return self.arena_rune_equip
        if key == "rta":
            return self.rta_rune_equip
        return {}

    def artifact_equip_for_mode(self, mode: str) -> Dict[int, List[int]]:
        """unit_id -> artifact ids of the mode's deck (same modes as rune_equip_for_mode)."""
        key = str(mode or "").strip().lower()
        if key in self.deck_equip:
            return self.deck_equip[key][1]
        if key in ("siege", "guild"):
            return self.guild_artifact_equip
        if key == "arena":
            return self.arena_artifact_equip
        if key == "rta":
            return self.rta_artifact_equip
        return {}

    def equipped_artifacts_for(self, unit_id: int, mode: str = "pve", fill_missing_from_pve: bool = True) -> Dict[int, "Artifact"]:
        """artifact type (1/2) -> artifact of *unit_id* in the mode's deck.

        PvE artifacts fill the missing types, or (fill_missing_from_pve=False) are used
        only when the deck has none at all."""
        by_id = {int(a.artifact_id): a for a in (self.artifacts or [])}
        out: Dict[int, Artifact] = {}
        for aid in (self.artifact_equip_for_mode(mode).get(int(unit_id), []) or []):
            art = by_id.get(int(aid))
            art_type = int(getattr(art, "type_", 0) or 0) if art is not None else 0
            if art_type in (1, 2) and art_type not in out:
                out[art_type] = art
        if len(out) >= 2 or (out and not fill_missing_from_pve) or (
            mode in self.deck_equip and int(unit_id) in self.deck_equip[mode][0]  # a saved deck is complete as it is
        ):
            return out
        for art in (self.artifacts or []):
            art_type = int(getattr(art, "type_", 0) or 0)
            if int(getattr(art, "occupied_id", 0) or 0) == int(unit_id) and art_type in (1, 2) and int(art.artifact_id or 0) > 0:
                out.setdefault(art_type, art)
        return out

    def equipped_runes_for(self, unit_id: int, mode: str = "pve") -> List[Rune]:
        """Return the runes equipped on *unit_id* for the given mode.

        mode: "pve" (default occupied_id), "siege"/"guild", "arena", "rta"
        Falls back to PVE runes if the mode has no data.
        """
        rune_ids = self.rune_equip_for_mode(mode).get(unit_id)
        if rune_ids:
            by_id = self.runes_by_id()
            runes = [by_id[rid] for rid in rune_ids if rid in by_id]
            if runes:
                return sorted(runes, key=lambda r: int(r.slot_no or 0))

        # fallback: PVE runes (occupied_type==1, occupied_id==unit_id)
        return sorted(
            [r for r in self.runes if r.occupied_type == 1 and int(r.occupied_id or 0) == int(unit_id)],
            key=lambda r: int(r.slot_no or 0),
        )


# ============================================================
# Stat computation: base + rune bonuses
# ============================================================
# Main stat at +15 by rune stars (ancient runes match their normal counterpart).
_MAINSTAT_AT_15: Dict[int, Dict[int, int]] = {
    6: {1: 2448, 2: 63, 3: 160, 4: 63, 5: 160, 6: 63, 8: 42, 9: 58, 10: 80, 11: 64, 12: 64},
    5: {1: 2088, 2: 51, 3: 135, 4: 51, 5: 135, 6: 51, 8: 39, 9: 47, 10: 65, 11: 51, 12: 51},
}


def projected_mainstat_value(rune: Rune) -> int:
    """Main stat as if the rune were +15. From +12 on a rune has all its substats, so only the main stat grows."""
    eff_id, raw = (int(v or 0) for v in (rune.pri_eff or (0, 0))[:2])
    upgrade = int(rune.upgrade_curr or 0)
    if raw <= 0 or upgrade < 12 or upgrade >= 15:
        return raw
    at_15 = _MAINSTAT_AT_15.get(int(rune.rune_class or 0) % 10, {}).get(eff_id)
    return int(at_15) if at_15 else int(round(raw * 15.0 / upgrade))


def team_set_bonus(unit: Unit, sets_by_member: Iterable[Iterable[int]]) -> Dict[str, int]:
    """What the completed Fight, Tolerance, ... sets of the team add to one monster, like a leader skill.

    *sets_by_member* holds the rune set ids each member wears; pass only the monster's own in RTA."""
    percent: Dict[str, int] = {}
    for set_ids in sets_by_member:
        worn = Counter(set_ids)
        for sid, (stat, amount) in TEAM_SET_BONUS.items():
            if done := worn[sid] // SET_SIZES[sid]:
                percent[stat] = percent.get(stat, 0) + amount * done
    base = {"HP": unit.base_con * 15, "ATK": unit.base_atk, "DEF": unit.base_def}
    return {stat: int(base[stat] * pct / 100) if stat in base else pct for stat, pct in percent.items()}


def compute_unit_stats(unit: Unit, equipped_runes: List[Rune],
                       speed_lead_pct: int = 0,
                       sky_tribe_totem_spd_pct: int = 0,
                       relic_pct: Dict[str, int] | None = None,
                       at_15: bool = False) -> Dict[str, int]:
    """Compute total stats for a unit including all rune bonuses and set bonuses.

    *equipped_runes* must already be filtered to the runes on this unit.
    *speed_lead_pct* is the best speed-lead percentage in the team (0 if none).
    *sky_tribe_totem_spd_pct* is the account-wide SPD building bonus in percent.
    *relic_pct* is AccountData.relic_stat_pct(unit_id) (engraved relic main property).
    *at_15*: +12..14 runes count as +15, like in the optimizers.
    """
    base_hp  = int((unit.base_con or 0) * 15)
    base_atk = int(unit.base_atk or 0)
    base_def = int(unit.base_def or 0)
    base_spd = int(unit.base_spd or 0)
    base_cr  = int(unit.crit_rate or 15)
    base_cd  = int(unit.crit_dmg or 50)
    base_res = int(unit.base_res or 15)
    base_acc = int(unit.base_acc or 0)

    flat_hp = flat_atk = flat_def = 0
    pct_hp = pct_atk = pct_def = 0
    add_spd = add_cr = add_cd = add_res = add_acc = 0
    rune_set_ids: List[int] = []

    def _acc(eff_id: int, value: int) -> None:
        nonlocal flat_hp, flat_atk, flat_def, pct_hp, pct_atk, pct_def
        nonlocal add_spd, add_cr, add_cd, add_res, add_acc
        m = {1: 'fhp', 2: 'php', 3: 'fatk', 4: 'patk', 5: 'fdef', 6: 'pdef',
             8: 'spd', 9: 'cr', 10: 'cd', 11: 'res', 12: 'acc'}
        k = m.get(eff_id)
        if k == 'fhp':   flat_hp  += value
        elif k == 'php':  pct_hp   += value
        elif k == 'fatk': flat_atk += value
        elif k == 'patk': pct_atk  += value
        elif k == 'fdef': flat_def += value
        elif k == 'pdef': pct_def  += value
        elif k == 'spd':  add_spd  += value
        elif k == 'cr':   add_cr   += value
        elif k == 'cd':   add_cd   += value
        elif k == 'res':  add_res  += value
        elif k == 'acc':  add_acc  += value

    for rune in equipped_runes:
        rune_set_ids.append(int(rune.set_id or 0))
        try:
            _acc(int(rune.pri_eff[0] or 0), projected_mainstat_value(rune) if at_15 else int(rune.pri_eff[1] or 0))
        except Exception:
            pass
        try:
            _acc(int(rune.prefix_eff[0] or 0), int(rune.prefix_eff[1] or 0))
        except Exception:
            pass
        for sec in (rune.sec_eff or []):
            if not sec:
                continue
            try:
                eff = int(sec[0] or 0)
                val = int(sec[1] or 0)
                grind = int(sec[3] or 0) if len(sec) >= 4 else 0
                _acc(eff, val + grind)
            except Exception:
                continue

    # set bonuses
    for sid, (eff_id, bonus) in SET_STAT_BONUS.items():
        _acc(int(eff_id), int(bonus) * (rune_set_ids.count(int(sid)) // int(SET_SIZES.get(int(sid), 2))))
    relic_pct = relic_pct or {}
    pct_hp += int(relic_pct.get("HP", 0))
    pct_atk += int(relic_pct.get("ATK", 0))
    pct_def += int(relic_pct.get("DEF", 0))
    swift_sets = rune_set_ids.count(3) // 4
    spd_from_swift = int(base_spd * (25 * swift_sets) / 100)
    spd_from_lead = int(base_spd * speed_lead_pct / 100)
    spd_from_totem = int(base_spd * int(sky_tribe_totem_spd_pct or 0) / 100)

    return {
        "HP":  int(base_hp  + flat_hp  + base_hp  * pct_hp  // 100),
        "ATK": int(base_atk + flat_atk + base_atk * pct_atk // 100),
        "DEF": int(base_def + flat_def + base_def * pct_def // 100),
        "SPD": int(base_spd + add_spd + spd_from_swift + spd_from_lead + spd_from_totem),
        "CR":  int(base_cr  + add_cr),
        "CD":  int(base_cd  + add_cd),
        "RES": int(base_res + add_res),
        "ACC": int(base_acc + add_acc),
    }
