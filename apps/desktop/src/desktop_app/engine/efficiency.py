"""Rune and artifact efficiency calculations."""
from __future__ import annotations

import dataclasses
import itertools
import statistics
from typing import Container, Dict, List, Literal, Optional, Tuple

from desktop_app.domain.models import AccountData, Artifact, Rune


# ============================================================
# Rune efficiency
# ============================================================
# Formula (SWOP-style):
#   (1 + (HP%+ATK%+DEF%+ACC%+RES%)/40 + (SPD+CR%)/30 + CD%/35
#        + HP_flat/1875*0.35 + (ATK_flat+DEF_flat)/100*0.35) / 2.8
#
# Only substats (sec_eff incl. grinds) + prefix_eff. Main stat excluded.
# Returns percentage, e.g. 85.3  (max ~137.5 for perfect Legend with innate).

# The formula above as weight per point of each stat (effect id).
_EFF_WEIGHT: Dict[int, float] = {
    1: 0.35 / 1875, 2: 1 / 40, 3: 0.35 / 100, 4: 1 / 40, 5: 0.35 / 100, 6: 1 / 40,
    8: 1 / 30, 9: 1 / 30, 10: 1 / 35, 11: 1 / 40, 12: 1 / 40,
}

_ANCIENT_RUNE_CLASSES = {11, 12, 13, 14, 15, 16}

_GEM_MAX: Dict[Literal["hero", "legend"], Dict[int, int]] = {
    "hero": {
        1: 420, 2: 11, 3: 30, 4: 11, 5: 30, 6: 11, 8: 8, 9: 7, 10: 8, 11: 9, 12: 9,
    },
    "legend": {
        1: 580, 2: 13, 3: 40, 4: 13, 5: 40, 6: 13, 8: 10, 9: 9, 10: 10, 11: 11, 12: 11,
    },
}

_GRIND_MAX: Dict[Literal["hero", "legend"], Dict[int, int]] = {
    "hero": {1: 430, 2: 7, 3: 22, 4: 7, 5: 22, 6: 7, 8: 4},
    "legend": {1: 550, 2: 10, 3: 30, 4: 10, 5: 30, 6: 10, 8: 5},
}

# Ancient rune caps (community-verified values, e.g. SWOP/SWRT references):
# https://www.reddit.com/r/summonerswar/comments/sf5f79/ancient_grindsgems_table/
_GEM_MAX_ANCIENT: Dict[Literal["hero", "legend"], Dict[int, int]] = {
    "hero": {
        1: 480, 2: 13, 3: 34, 4: 13, 5: 34, 6: 13, 8: 9, 9: 8, 10: 10, 11: 11, 12: 11,
    },
    "legend": {
        1: 640, 2: 15, 3: 44, 4: 15, 5: 44, 6: 15, 8: 11, 9: 10, 10: 12, 11: 13, 12: 13,
    },
}

_GRIND_MAX_ANCIENT: Dict[Literal["hero", "legend"], Dict[int, int]] = {
    "hero": {1: 510, 2: 9, 3: 26, 4: 9, 5: 26, 6: 9, 8: 5},
    "legend": {1: 610, 2: 12, 3: 34, 4: 12, 5: 34, 6: 12, 8: 6},
}


def _is_ancient_rune(rune: Rune) -> bool:
    cls = int(getattr(rune, "origin_class", 0) or 0)
    if cls <= 0:
        cls = int(rune.rune_class or 0)
    return cls in _ANCIENT_RUNE_CLASSES


@dataclasses.dataclass(frozen=True)
class SubUpgrade:
    """What one substat still needs for the max efficiency; 0 = leave it."""

    gem: int = 0    # value of the enchanted gem that replaces the roll (its old grind is lost)
    grind: int = 0  # grind to put on
    stat: int = 0   # effect id the gem changes the substat to; 0 = it stays the same stat


def _parsed_subs(rune: Rune) -> List[tuple[int, float, int, float]]:
    """(effect id, rolled value, enchanted, grind), one entry per rune.sec_eff item."""
    subs: List[tuple[int, float, int, float]] = []
    for sec in (rune.sec_eff or []):
        try:
            subs.append((
                int(sec[0] or 0),
                float(sec[1] or 0),
                int(sec[2] or 0) if len(sec) >= 3 else 0,
                float(sec[3] or 0) if len(sec) >= 4 else 0.0,
            ))
        except Exception:
            subs.append((0, 0.0, 0, 0.0))
    return subs


_FLAT_STATS = {1, 3, 5}
_CRIT_SETS = {4, 5, 8}  # Blade, Rage, Fatal
_ONE_ROLL = {4: 8, 9: 6, 10: 7, 11: 8}  # highest value without a power-up in it
_NEVER_IN_SLOT = {1: {3, 5, 6}, 3: {3, 4, 5}}
_GEM_MIN_GAIN = 0.056  # 2 % efficiency: less is not worth a gem


def _gem_options(rune: Rune, subs: List[tuple[int, float, int, float]], i: int) -> List[int]:
    """What a gem may make of substat i, the best fit first: mostly the same stat with a higher value.
    Only flat stats and low rolls that do nothing for this rune are given up for one that suits the rest of it."""
    eff_id, value = subs[i][:2]
    slot = int(rune.slot_no or 0)
    main = int((rune.pri_eff or (0,))[0] or 0) if slot % 2 == 0 else 0  # the other slots have no choice
    others = {sub[0]: sub[1] for j, sub in enumerate(subs) if j != i}
    rest = {main, int((rune.prefix_eff or (0,))[0] or 0), *others}
    # a damage rune: by its set, by its main stat, by both crit stats or by one that got a power-up
    crit = (int(rune.set_id or 0) in _CRIT_SETS or main in (9, 10) or {9, 10} <= rest
            or any(others.get(stat, 0) > _ONE_ROLL[stat] for stat in (9, 10)))
    attack = crit and main not in (2, 6)  # with HP or DEF as main stat the damage does not come from ATK
    useless = ({11} if crit else {9, 10}) | (set() if attack else {4})
    if eff_id not in _FLAT_STATS and not (eff_id in useless and value <= _ONE_ROLL[eff_id]):
        return [eff_id]
    suits = [4] * attack + [2, 6, 8] + [9, 10] * crit + [12] + [11] * (not crit)
    options = [stat for stat in suits if stat not in rest and stat not in _NEVER_IN_SLOT.get(slot, ())]
    return options if eff_id in _FLAT_STATS else options + [eff_id]


def rune_upgrade_plan(rune: Rune, tier: Literal["hero", "legend"]) -> List[SubUpgrade]:
    """The gem and grinds behind rune_efficiency_max, one entry per rune.sec_eff item."""
    ancient = _is_ancient_rune(rune)
    return _upgrade_plan(
        rune, (_GEM_MAX_ANCIENT if ancient else _GEM_MAX)[tier], (_GRIND_MAX_ANCIENT if ancient else _GRIND_MAX)[tier])


def _upgrade_plan(rune: Rune, gem_caps: Dict[int, int], grind_caps: Dict[int, int], regrind: float = 1.0) -> List[SubUpgrade]:
    """*regrind*: share of the highest value that a grind already on the rune must be below to be replaced."""
    subs = _parsed_subs(rune)

    # 1) Max grinds on existing grindable substats
    plan = [SubUpgrade(grind=cap) if (cap := grind_caps.get(eff_id, 0)) * regrind > grind else SubUpgrade()
            for eff_id, _val, _enchanted, grind in subs]

    # 2) At most one gem upgrade, where it adds the most efficiency, and only if no sub was already enchanted
    #    (prevents unrealistic stacking and aligns with in-game one-gem behavior)
    if any(enchanted == 1 for _, _, enchanted, _ in subs):
        return plan
    best, best_gain = None, _GEM_MIN_GAIN
    for i, (eff_id, val, _enchanted, grind) in enumerate(subs):
        now = (val + (plan[i].grind or grind)) * _EFF_WEIGHT.get(eff_id, 0.0)
        for stat in _gem_options(rune, subs, i):
            gem, new_grind = gem_caps.get(stat, 0), grind_caps.get(stat, 0)
            gain = (gem + new_grind) * _EFF_WEIGHT.get(stat, 0.0) - now
            if gem and gain > best_gain + 1e-9 and (stat != eff_id or gem > val):
                best, best_gain = (i, SubUpgrade(gem, new_grind, stat if stat != eff_id else 0)), gain
    if best:
        plan[best[0]] = best[1]
    return plan


def _rune_efficiency_internal(rune: Rune, plan: List[SubUpgrade] | None = None) -> float:
    score = 1.0
    # prefix (innate) stat
    try:
        score += float(rune.prefix_eff[1] or 0) * _EFF_WEIGHT.get(int(rune.prefix_eff[0] or 0), 0.0)
    except Exception:
        pass

    # substats: as they are (incl. grinds), or after following the upgrade plan
    subs = _parsed_subs(rune)
    plan = plan or [SubUpgrade()] * len(subs)
    for (eff_id, val, _enchanted, grind), up in zip(subs, plan):
        total = up.gem + up.grind if up.gem else val + (up.grind or grind)
        score += total * _EFF_WEIGHT.get(up.stat or eff_id, 0.0)
    return round(score / 2.8 * 100, 2)


def rune_efficiency(rune: Rune) -> float:
    return _rune_efficiency_internal(rune)


def rune_efficiency_max(rune: Rune, tier: Literal["hero", "legend"]) -> float:
    return _rune_efficiency_internal(rune, rune_upgrade_plan(rune, tier))


# ============================================================
# What the stock allows right now
# ============================================================
# craft_type of the stones that fit a rune, and their set: 0 = that of the rune, 99 = Immemorial, fits every set.
# Ancient stones only go on ancient runes; whether normal ones do as well is not certain, so they are not planned there.
_GEM_TYPES = {False: ((3, 99), (1, 0)), True: ((5, 0),)}
_GRIND_TYPES = {False: ((4, 99), (2, 0)), True: ((6, 0),)}
_REGRIND_BELOW = 0.7  # an average roll of a stone is about 3/4 of its highest value: only replace less than that


@dataclasses.dataclass(frozen=True)
class StockPlan:
    subs: List[SubUpgrade]  # one entry per rune.sec_eff item
    efficiency: float       # with the highest value of every stone
    stones: List[Tuple[int, int]]  # keys of AccountData.rune_stones, one per use


def _stock_caps(rune: Rune, stock: Dict[Tuple[int, int], int], types, tables) -> Dict[int, Tuple[int, Tuple[int, int]]]:
    """Stat -> (highest value, stone) of the best stone in stock for this rune."""
    ancient = _is_ancient_rune(rune)
    out: Dict[int, Tuple[int, Tuple[int, int]]] = {}
    for grade, tier in ((4, "hero"), (5, "legend")):  # the better one overwrites, and so does the set's own stone
        for craft_type, any_set in types[ancient]:
            for stat, cap in tables[ancient][tier].items():
                stone = (craft_type, (any_set or int(rune.set_id or 0)) * 10000 + stat * 100 + grade + 10 * ancient)
                if stock.get(stone, 0) > 0:
                    out[stat] = (cap, stone)
    return out


def _stock_plan(rune: Rune, stock: Dict[Tuple[int, int], int]) -> StockPlan:
    gems = _stock_caps(rune, stock, _GEM_TYPES, (_GEM_MAX, _GEM_MAX_ANCIENT))
    grinds = _stock_caps(rune, stock, _GRIND_TYPES, (_GRIND_MAX, _GRIND_MAX_ANCIENT))
    subs = _upgrade_plan(rune, {stat: cap for stat, (cap, _) in gems.items()}, {stat: cap for stat, (cap, _) in grinds.items()},
                         _REGRIND_BELOW)
    stones = []
    for (eff_id, *_rest), up in zip(_parsed_subs(rune), subs):
        stat = up.stat or eff_id
        stones += [caps[stat][1] for used, caps in ((up.gem, gems), (up.grind, grinds)) if used]
    return StockPlan(subs, _rune_efficiency_internal(rune, subs), stones)


def worn_runes(account: AccountData) -> Dict[int, Tuple[int, str]]:
    """rune_id -> (unit that wears it, "" or the mode it only does so in, see rune_equip_for_mode).
    Only units at 6* level 40 count: what a smaller one wears is parked there and says nothing about the account."""
    small = {int(uid) for uid, u in account.units_by_id.items() if (int(u.unit_class or 0), int(u.unit_level or 0)) < (6, 40)}
    worn = {int(r.rune_id): (int(r.occupied_id or 0), "") for r in account.runes
            if int(r.occupied_type or 0) == 1 and int(r.occupied_id or 0) not in small}
    for mode in ("rta", "siege", "arena", *account.deck_equip):
        for uid, ids in account.rune_equip_for_mode(mode).items():
            for rid in ids if int(uid) not in small else ():
                worn.setdefault(int(rid), (int(uid), mode))
    return worn


def _kind(rune: Rune) -> Tuple[int, int, int]:
    """Runes that can replace each other: same set, slot and main stat."""
    return int(rune.set_id or 0), int(rune.slot_no or 0), int((rune.pri_eff or (0,))[0] or 0)


def weakest_worn(account: AccountData, worn: Container[int], value=rune_efficiency) -> Dict[Tuple[int, int, int], Rune]:
    """The worn +12 rune of every kind with the lowest *value*."""
    finished = [r for r in account.runes if int(r.rune_id) in worn and int(r.upgrade_curr or 0) >= 12]
    return {_kind(r): r for r in sorted(finished, key=value, reverse=True)}  # the last one stays


def stock_plans(account: AccountData) -> Dict[int, StockPlan]:
    """rune_id -> what to gem and grind with the stones in stock. Every stone is planned once: for worn runes first,
    then for those that end up best, or the best stones would go to the worst runes. Runes nobody wears only count if
    they get better than the weakest worn one of their kind."""
    worn = worn_runes(account)
    weakest = weakest_worn(account, worn)
    left = dict(account.rune_stones)
    queue = []
    for rune in account.runes:
        if int(rune.upgrade_curr or 0) >= 12 and (int(rune.rune_id) in worn or _kind(rune) in weakest):
            plan = _stock_plan(rune, left)
            if plan.stones:
                queue.append((int(rune.rune_id) not in worn, -plan.efficiency, int(rune.rune_id), rune))
    out: Dict[int, StockPlan] = {}
    for unworn, _efficiency, rune_id, rune in sorted(queue, key=lambda entry: entry[:3]):
        plan = _stock_plan(rune, left)
        if not plan.stones or (unworn and plan.efficiency <= rune_efficiency(weakest[_kind(rune)])):
            continue
        for stone in plan.stones:
            left[stone] -= 1
        out[rune_id] = plan
    return out


# ============================================================
# Runes below +12: raise, try or sell
# ============================================================
# Average and highest roll of a 6* rune; the lower grades by share of it, like the main stats
_ROLL: Dict[int, Tuple[float, float]] = {
    1: (255, 375), 2: (6.5, 8), 3: (15, 20), 4: (6.5, 8), 5: (15, 20), 6: (6.5, 8),
    8: (5, 6), 9: (5, 6), 10: (5.5, 7), 11: (6, 8), 12: (6, 8),
}
_GRADE_SHARE = {6: 1.0, 5: 0.85, 4: 0.7, 3: 0.6, 2: 0.4, 1: 0.25}
_HIGH_SPD = 18  # three good rolls: worth a try whatever the rest of the rune looks like


@dataclasses.dataclass(frozen=True)
class RuneCheck:
    """All values are the efficiency at +12 with the best Hero gem and grinds, like rune_efficiency_max."""

    verdict: str    # raise | test | sell | keep
    average: float
    best: float
    weakest: float  # of the worn runes of the same kind, 0 = nobody wears one
    rival: Optional[Rune] = None  # that weakest one


def _outcomes(rune: Rune, high: bool) -> List[Rune]:
    """What the rune can look like at +12, every outcome equally likely, with average or highest rolls.
    Power-ups first raise the substats it dropped with, the rest add new ones."""
    share = _GRADE_SHARE.get(int(rune.rune_class or 0) % 10, 1.0)
    subs = [tuple(sec) for sec in rune.sec_eff or [] if sec]
    new = max(0, 4 - len(subs))
    raised = max(0, 4 - min(12, int(rune.upgrade_curr or 0)) // 3 - new) if subs else 0
    taken = {int((eff or (0,))[0] or 0) for eff in (rune.pri_eff, rune.prefix_eff, *subs)}
    free = [stat for stat in _ROLL if stat not in taken and stat not in _NEVER_IN_SLOT.get(int(rune.slot_no or 0), ())]
    out = []
    for picks in itertools.product(range(len(subs)), repeat=raised):
        rolled = [(sec[0], sec[1] + picks.count(i) * _ROLL.get(int(sec[0]), (0, 0))[high] * share, *sec[2:]) for i, sec in enumerate(subs)]
        for added in itertools.combinations(free, new):
            out.append(dataclasses.replace(rune, upgrade_curr=12, sec_eff=rolled + [(stat, _ROLL[stat][high] * share, 0, 0) for stat in added]))
    return out


def rune_checks(account: AccountData) -> Dict[int, RuneCheck]:
    """rune_id -> what to do with every rune below +12, measured by the weakest worn rune of its kind."""
    worn = worn_runes(account)

    def finished(rune: Rune) -> float:
        main_lost = 1 - _GRADE_SHARE.get(int(rune.rune_class or 0) % 10, 1.0)  # not part of the efficiency formula
        return rune_efficiency_max(rune, "hero") - main_lost / 2.8 * 100

    weakest = weakest_worn(account, worn, finished)
    # With only one strong rune of a kind the weakest says little: a rune above the middle of all worn ones is not sold.
    usual = statistics.median([finished(r) for r in account.runes if int(r.rune_id) in worn and int(r.upgrade_curr or 0) >= 12] or [0.0])
    out: Dict[int, RuneCheck] = {}
    for rune in account.runes:
        if int(rune.upgrade_curr or 0) >= 12:
            continue
        average = [finished(r) for r in _outcomes(rune, False)]
        lucky = _outcomes(rune, True)
        mean, best, rival = sum(average) / len(average), max(map(finished, lucky)), weakest.get(_kind(rune))
        bar = finished(rival) if rival else 0.0
        flat_main = int(rune.slot_no or 0) % 2 == 0 and int((rune.pri_eff or (0,))[0] or 0) in _FLAT_STATS
        spd = max(sec[1] for r in lucky for sec in (*r.sec_eff, (8, 0)) if sec[0] == 8)
        if flat_main or bar and best <= min(bar, usual):
            keep = int(rune.rune_id) in worn or int(rune.rune_id) in account.locked_rune_ids
            verdict = "test" if spd >= _HIGH_SPD else "keep" if keep else "sell"
        else:
            verdict = "raise" if bar and mean > bar else "test"
        out[int(rune.rune_id)] = RuneCheck(verdict, round(mean, 1), round(best, 1), round(bar, 1), rival)
    return out


# ============================================================
# Artifact efficiency
# ============================================================
# Formula (SWOP/SWGT-style): Efficiency% = SUM(value / most the effect can reach with all 4 power-ups) / 1.6
# Optional score representation: score = ROUND(SUM * 125), Eff% ~= score / 2

# effect id -> that maximum, as in the SWEX plugins cooye/swex-artifact-efficiency and Zigall/swex-artifact (2026-12)
_ARTIFACT_DIVISOR: Dict[int, float] = {
    **dict.fromkeys((211, 213), 15.0),
    **dict.fromkeys((205, 208, 209, 210, 212, 214, 219, 220, 224, 225), 20.0),
    **dict.fromkeys((204, 226, 300, 301, 302, 303, 304), 25.0),
    **dict.fromkeys((200, 201, 202), 70.0),
    215: 40.0, 218: 1.5, 221: 200.0, 223: 60.0,
}  # everything else: 30


def _artifact_worth(effect_id: int, value: float) -> float:
    return value / _ARTIFACT_DIVISOR.get(effect_id, 30.0)


def _artifact_effects(art: Artifact) -> List[tuple[int, float]]:
    """(effect id, value), one entry per art.sec_effects item; (0, 0) for unreadable ones."""
    effects: List[tuple[int, float]] = []
    for sec in art.sec_effects or []:
        try:
            effects.append((int(sec[0]), float(sec[1])))
        except (IndexError, TypeError, ValueError):
            effects.append((0, 0.0))
    return effects


def artifact_score(art: Artifact) -> float:
    json_score = float(getattr(art, "json_score", 0.0) or 0.0)
    if json_score > 0.0:
        return round(json_score, 2)
    return round(sum(_artifact_worth(*effect) for effect in _artifact_effects(art)) * 125.0, 2)


def artifact_efficiency(art: Artifact) -> float:
    return round(artifact_score(art) / 2.0, 2)


@dataclasses.dataclass(frozen=True)
class ArtifactConversion:
    index: int   # which entry of art.sec_effects to convert
    effect: int  # effect id it should become
    value: float  # the most it can reach; the game rolls the value


_ARTIFACT_DAMAGE = {210, 222, 223, 224, 225, 300, 301, 302, 303, 304, 400, 401, 402, 403, 410, 411}
_ARTIFACT_DEFENCE = {214, 305, 306, 307, 308, 309}
_ARTIFACT_SUPPORT = {404, 405, 406, 407, 408, 409}  # recovery and accuracy of one skill
_ARTIFACT_ONE_SKILL = {400, 401, 402, 403, 410} | _ARTIFACT_SUPPORT
_ADDED_DAMAGE = {100: 218, 101: 219, 102: 220}  # main stat HP/ATK/DEF -> additional damage by the same stat
# Highest values a conversion can roll, read off the in-game list (2026-12). Effects that are missing there are gone.
_CONVERSION_MAX = {
    **dict.fromkeys((210, 214, 219, 220, 224, 225), 6),
    **dict.fromkeys((226, 300, 301, 302, 303, 304), 8),
    **dict.fromkeys((206, 222, 305, 306, 307, 308, 309, 400, 401, 404, 405, 406, 407, 408, 409, 410, 411), 9),
    215: 12, 218: 0.5, 221: 60, 223: 18,
}
_MERGED = {204: 226, 205: 226, 208: 225, 209: 225, 402: 410, 403: 410}  # old effect -> the one that replaced it
_CONVERSION_MIN_GAIN = 0.016  # 1 % efficiency


def artifact_conversion_plan(art: Artifact) -> ArtifactConversion | None:
    """The one effect worth converting: the lowest roll, among equal ones what does not suit the artifact.
    What suits is rolled again for a higher value, but effects of a single skill make room for additional damage.
    Power-ups on the effect would be lost, so only effects worth no more than a first roll are given up;
    a converted effect is the only one that can be converted again."""
    if int(art.attribute or 0) == 98:
        return None  # intangible artifacts can't be converted
    effects = _artifact_effects(art)
    worth = [_artifact_worth(eff, val) for eff, val in effects]
    converted = [i for i, sec in enumerate(art.sec_effects or []) if any(sec[3:5])]
    main = int((art.pri_effect or (0,))[0] or 0)
    # additional damage by the stat that was converted to or got power-ups, otherwise by the main stat
    added = max([(0.2 + 1e-9, _ADDED_DAMAGE.get(main, 219))] + [
        (worth[i] + (i in converted), eff) for i, (eff, _val) in enumerate(effects) if eff in _ADDED_DAMAGE.values()])[1]

    def total(group: set[int]) -> float:
        return sum(w for (eff, _val), w in zip(effects, worth) if eff in group)

    defence = total(_ARTIFACT_DEFENCE)
    if main == 101 or total(_ARTIFACT_DAMAGE) > defence:  # additional damage is for bruisers and walls, too
        targets, useless = (added, 222, 223, 224), _ARTIFACT_DEFENCE | _ARTIFACT_SUPPORT
    else:
        walls = defence > total({218, 219, 220, 221})
        targets, useless = (214, added, 226) if walls else (added, 214, 226), _ARTIFACT_DAMAGE
    useless = useless | set(_ADDED_DAMAGE.values()) - {added}

    plans = []
    for i in converted or [i for i, w in enumerate(worth) if 0 < w <= 0.2 + 1e-9]:
        eff = effects[i][0]
        others = {other for j, (other, _val) in enumerate(effects) if j != i}
        goals = (_MERGED.get(eff, eff), *targets)
        if eff in _ARTIFACT_ONE_SKILL and i not in converted:
            goals = targets if eff in useless else (added, *goals)
        elif eff in useless and eff not in _ARTIFACT_ONE_SKILL:
            goals = targets
        goal = next((g for g in goals if g in _CONVERSION_MAX and g not in others), 0)
        if goal and _artifact_worth(goal, _CONVERSION_MAX[goal]) - worth[i] >= _CONVERSION_MIN_GAIN:
            plans.append((round(worth[i], 3), eff not in useless, i, goal))
    if not plans:
        return None
    _worth, _suits, i, goal = min(plans)
    return ArtifactConversion(i, goal, _CONVERSION_MAX[goal])


def artifact_efficiency_max(art: Artifact) -> float:
    """Efficiency after the best possible outcome of artifact_conversion_plan."""
    plan = artifact_conversion_plan(art)
    if plan is None:
        return artifact_efficiency(art)
    gain = _artifact_worth(plan.effect, plan.value) - _artifact_worth(*_artifact_effects(art)[plan.index])
    return round(artifact_efficiency(art) + gain / 1.6 * 100, 2)


# ============================================================
# Batch helpers
# ============================================================

def rune_efficiencies(runes: List[Rune]) -> List[float]:
    return [rune_efficiency(r) for r in runes]




def sub_spd(rune: Rune) -> int:
    """SPD of the substats, with grinds."""
    return sum(int(sec[1] or 0) + int(sec[3] or 0 if len(sec) > 3 else 0) for sec in rune.sec_eff or [] if sec and int(sec[0] or 0) == 8)


def rune_spd(rune: Rune) -> int:
    """All SPD of the rune: main stat, innate stat and substats."""
    return sub_spd(rune) + sum(int(stat[1] or 0) for stat in (rune.pri_eff, rune.prefix_eff) if stat and int(stat[0] or 0) == 8)


def fastest_builds(runes: List[Rune], set_id: int, rest: int = 0, count: int = 1) -> List[Dict[int, Rune]]:
    """The builds with the most SPD as slot -> rune, fastest first; no rune is in two of them. Four runes are of the set,
    the other two of the set *rest* (0 = any, a broken build)."""
    builds: List[Dict[int, Rune]] = []
    runes = sorted(runes, key=rune_spd)
    while len(builds) < count:
        used = {rune.rune_id for build in builds for rune in build.values()}
        best = {}  # (set or 0 = any, slot) -> fastest rune
        for rune in runes:
            if rune.rune_id not in used:
                best[0, int(rune.slot_no or 0)] = best[int(rune.set_id or 0), int(rune.slot_no or 0)] = rune
        options = [{slot: best.get((set_id if slot in four else rest, slot)) for slot in range(1, 7)}
                   for four in itertools.combinations(range(1, 7), 4)]
        build = max((option for option in options if all(option.values())), key=lambda option: sum(map(rune_spd, option.values())), default=None)
        if build is None:
            break
        builds.append(build)
    return builds
