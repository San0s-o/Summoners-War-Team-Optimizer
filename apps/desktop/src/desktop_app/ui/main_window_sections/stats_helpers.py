from __future__ import annotations

from typing import Dict, List, Tuple

from desktop_app.domain.models import projected_mainstat_value, team_set_bonus
from desktop_app.domain.monster_db import leader_bonus
from desktop_app.domain.presets import SET_SIZES, SET_STAT_BONUS
from desktop_app.ui.main_window_sections.optimizer_context import lead_of, off_leader_uid
from desktop_app.ui.siege_cards_widget import _artifact_stat_bonus

def unit_base_stats(window, unit_id: int) -> Dict[str, int]:
    if not window.account:
        return {}
    u = window.account.units_by_id.get(unit_id)
    if not u:
        return {}
    return {
        "HP": int((u.base_con or 0) * 15),
        "ATK": int(u.base_atk or 0),
        "DEF": int(u.base_def or 0),
        "SPD": int(u.base_spd or 0),
        "CR": int(u.crit_rate or 15),
        "CD": int(u.crit_dmg or 50),
        "RES": int(u.base_res or 15),
        "ACC": int(u.base_acc or 0),
    }


def unit_leader_bonus(window, unit_id: int, team_unit_ids: List[int]) -> Dict[str, int]:
    unit = window.account.units_by_id.get(unit_id) if window.account else None
    if not unit:
        return {}
    return leader_bonus(window._team_leader_skill(team_unit_ids), unit, window.monster_db.element_for(unit.unit_master_id))


def unit_team_set_bonus(window, unit_id: int, team_unit_ids: List[int], runes_by_unit: Dict[int, Dict[int, int]]) -> Dict[str, int]:
    """Fight, Tolerance, ... sets of the shown team; in RTA the team is only known after the draft."""
    unit = window.account.units_by_id.get(unit_id) if window.account else None
    if not unit:
        return {}
    alone = str(getattr(window, "_result_mode_context", "") or "").strip().lower() == "rta"
    set_of = {r.rune_id: int(r.set_id or 0) for r in window.account.runes}
    return team_set_bonus(unit, (
        [set_of.get(int(rid), 0) for rid in (runes_by_unit.get(uid) or {}).values()] for uid in ([unit_id] if alone else team_unit_ids)
    ))


def unit_totem_bonus(window, unit_id: int) -> Dict[str, int]:
    out: Dict[str, int] = {}
    if not window.account:
        return out
    u = window.account.units_by_id.get(unit_id)
    if not u:
        return out
    pct = int(window.account.sky_tribe_totem_spd_pct or 0)
    if pct > 0:
        out["SPD"] = int(int(u.base_spd or 0) * pct / 100)
    return out


def unit_final_spd_value(
    window,
    unit_id: int,
    team_unit_ids: List[int],
    runes_by_unit: Dict[int, Dict[int, int]],
    artifacts_by_unit: Dict[int, Dict[int, int]] | None = None,
) -> int:
    if not window.account:
        return 0
    u = window.account.units_by_id.get(unit_id)
    if not u:
        return 0
    base_spd = int(u.base_spd or 0)
    rune_lookup = {r.rune_id: r for r in window.account.runes}
    rune_ids = list((runes_by_unit.get(unit_id) or {}).values())

    rune_spd_flat = 0
    rune_set_ids: List[int] = []
    for rid in rune_ids:
        rune = rune_lookup.get(int(rid))
        if not rune:
            continue
        rune_set_ids.append(int(rune.set_id or 0))
        rune_spd_flat += window._spd_from_stat_tuple((rune.pri_eff[0], projected_mainstat_value(rune)))
        rune_spd_flat += window._spd_from_stat_tuple(rune.prefix_eff)
        rune_spd_flat += window._spd_from_substats(rune.sec_eff)

    swift_sets = rune_set_ids.count(3) // 4
    set_spd_pct = 25 * swift_sets
    set_spd_bonus = int(base_spd * set_spd_pct / 100)
    totem_spd_bonus = int(base_spd * int(window.account.sky_tribe_totem_spd_pct or 0) / 100)

    lead_spd_bonus = window._unit_leader_bonus(unit_id, team_unit_ids).get("SPD", 0)
    return int(base_spd + rune_spd_flat + set_spd_bonus + totem_spd_bonus + lead_spd_bonus)


def unit_final_stats_values(
    window,
    unit_id: int,
    team_unit_ids: List[int],
    runes_by_unit: Dict[int, Dict[int, int]],
    artifacts_by_unit: Dict[int, Dict[int, int]] | None = None,
) -> Dict[str, int]:
    if not window.account:
        return {}
    u = window.account.units_by_id.get(unit_id)
    if not u:
        return {}

    base_hp = int((u.base_con or 0) * 15)
    base_atk = int(u.base_atk or 0)
    base_def = int(u.base_def or 0)
    base_spd = int(u.base_spd or 0)
    base_cr = int(u.crit_rate or 15)
    base_cd = int(u.crit_dmg or 50)
    base_res = int(u.base_res or 15)
    base_acc = int(u.base_acc or 0)

    flat_hp = flat_atk = flat_def = 0
    pct_hp = pct_atk = pct_def = 0
    add_spd = add_cr = add_cd = add_res = add_acc = 0

    rune_lookup = {r.rune_id: r for r in window.account.runes}
    rune_ids = list((runes_by_unit.get(unit_id) or {}).values())
    rune_set_ids: List[int] = []

    def _acc_stat(eff_id: int, value: int) -> None:
        nonlocal flat_hp, flat_atk, flat_def, pct_hp, pct_atk, pct_def
        nonlocal add_spd, add_cr, add_cd, add_res, add_acc
        if eff_id == 1:
            flat_hp += int(value or 0)
        elif eff_id == 2:
            pct_hp += int(value or 0)
        elif eff_id == 3:
            flat_atk += int(value or 0)
        elif eff_id == 4:
            pct_atk += int(value or 0)
        elif eff_id == 5:
            flat_def += int(value or 0)
        elif eff_id == 6:
            pct_def += int(value or 0)
        elif eff_id == 8:
            add_spd += int(value or 0)
        elif eff_id == 9:
            add_cr += int(value or 0)
        elif eff_id == 10:
            add_cd += int(value or 0)
        elif eff_id == 11:
            add_res += int(value or 0)
        elif eff_id == 12:
            add_acc += int(value or 0)

    for rid in rune_ids:
        rune = rune_lookup.get(int(rid))
        if not rune:
            continue
        rune_set_ids.append(int(rune.set_id or 0))
        try:
            _acc_stat(int(rune.pri_eff[0] or 0), projected_mainstat_value(rune))  # +12..14 count as +15
        except Exception:
            pass
        try:
            _acc_stat(int(rune.prefix_eff[0] or 0), int(rune.prefix_eff[1] or 0))
        except Exception:
            pass
        for sec in (rune.sec_eff or []):
            if not sec:
                continue
            try:
                eff = int(sec[0] or 0)
                val = int(sec[1] or 0)
                grind = int(sec[3] or 0) if len(sec) >= 4 else 0
                _acc_stat(eff, val + grind)
            except Exception:
                continue

    for sid, (eff_id, bonus) in SET_STAT_BONUS.items():
        _acc_stat(int(eff_id), int(bonus) * (rune_set_ids.count(int(sid)) // int(SET_SIZES.get(int(sid), 2))))
    relic_pct = window.account.relic_stat_pct(unit_id)
    pct_hp += relic_pct.get("HP", 0)
    pct_atk += relic_pct.get("ATK", 0)
    pct_def += relic_pct.get("DEF", 0)

    swift_sets = rune_set_ids.count(3) // 4
    spd_from_swift = int(base_spd * (25 * swift_sets) / 100)
    spd_from_totem = int(base_spd * int(window.account.sky_tribe_totem_spd_pct or 0) / 100)

    lead = window._unit_leader_bonus(unit_id, team_unit_ids)
    team_sets = unit_team_set_bonus(window, unit_id, team_unit_ids, runes_by_unit)
    worn = set((artifacts_by_unit or {}).get(unit_id, {}).values())
    art = _artifact_stat_bonus([a for a in window.account.artifacts if a.artifact_id in worn])
    total = {
        "HP": base_hp + flat_hp + int(base_hp * pct_hp / 100),
        "ATK": base_atk + flat_atk + int(base_atk * pct_atk / 100),
        "DEF": base_def + flat_def + int(base_def * pct_def / 100),
        "SPD": base_spd + add_spd + spd_from_swift + spd_from_totem,
        "CR": base_cr + add_cr,
        "CD": base_cd + add_cd,
        "RES": base_res + add_res,
        "ACC": base_acc + add_acc,
    }
    total = {stat: int(value + lead.get(stat, 0) + team_sets.get(stat, 0) + art[stat]) for stat, value in total.items()}
    relic = window.account.unit_relics.get(unit_id)  # its unique effect counts from battle start on
    bonus = relic.unique_stat_bonus({"HP": base_hp, "ATK": base_atk, "DEF": base_def}, total) if relic else {}
    return {stat: value + bonus.get(stat, 0) for stat, value in total.items()}


def team_leader_skill(window, team_unit_ids: List[int]):
    """The team's leader skill if it counts in the mode whose results are shown."""
    mode = str(getattr(window, "_result_mode_context", "") or "").strip().lower()
    if not window.account or not team_unit_ids or mode == "rta":  # RTA: the leader is only known after the draft
        return None
    if mode == "off_optimizer":
        return lead_of(window, off_leader_uid(window, team_unit_ids), window.off_pool_mode)
    return lead_of(window, team_unit_ids[0], "siege")


def spd_from_stat_tuple(_window, stat: Tuple[int, int] | Tuple[int, int, int, int]) -> int:
    if not stat:
        return 0
    try:
        if int(stat[0] or 0) != 8:
            return 0
        return int(stat[1] or 0)
    except Exception:
        return 0


def spd_from_substats(_window, subs: List[Tuple[int, int, int, int]]) -> int:
    total = 0
    for sec in subs or []:
        try:
            if int(sec[0] or 0) != 8:
                continue
            total += int(sec[1] or 0)
            if len(sec) >= 4:
                total += int(sec[3] or 0)
        except Exception:
            continue
    return total
