from __future__ import annotations

from dataclasses import dataclass, field, replace
from math import ceil
from typing import Dict, List, Set

from desktop_app.domain.models import AccountData
from desktop_app.domain.presets import Build, BuildStore
from desktop_app.engine.gpu_combo_optimizer import optimize_gpu_combo
from desktop_app.engine.greedy_optimizer import (
    GreedyRequest,
    GreedyResult,
    GreedyUnitResult,
    _is_attack_type_unit,
    optimize_greedy,
)


OFF_OPTIMIZER_MODE = "off_optimizer"
STRATEGY_FIRST_TURN = "first_turn"
STRATEGY_BOOSTED_DAMAGE = "boosted_damage"
STRATEGY_FIRST_TURN_DAMAGE = "first_turn_damage"
STRATEGY_SECOND_TURN = "second_turn"
STRATEGY_BRUISER = "bruiser"
# No race for the first turn: neither ticks nor ATB fills replace a unit's own speed over a long fight.
LONG_FIGHT_STRATEGIES = (STRATEGY_SECOND_TURN, STRATEGY_BRUISER)
# What the user can make of a unit, per strategy; any other choice counts as automatic there.
ROLE_CHOICES = {
    STRATEGY_FIRST_TURN_DAMAGE: ("opener", "support", "damage"),
    STRATEGY_BOOSTED_DAMAGE: ("opener", "damage"),
    STRATEGY_BRUISER: ("support", "damage"),
}
# The selection decides the team size: 3 units (Siege/WGB) or 4 units (Arena).
OFF_OPTIMIZER_MAX_TEAM_SIZE = 4
# Artifact effect 206: "SPD Increasing Effect +{}%".
SPD_BUFF_INCREASE_EFFECT_ID = 206
DEFAULT_SPD_BUFF_PCT = 30.0
# Build.stat_weights scale: 0.5 = neutral, 1.0 = double weight.
DAMAGE_STAT_WEIGHTS = {"ATK": 1.0, "CR": 1.0, "CD": 1.0}
TANK_STAT_WEIGHTS = {"HP": 1.0, "DEF": 1.0, "RES": 1.0}
# HP/DEF at 1.0 left supports slow whose artifacts scale with HP (the solver adds a bonus for that): Riley 259 instead of 302 SPD.
FAST_TANK_STAT_WEIGHTS = {"HP": 0.8, "DEF": 0.8, "SPD": 1.0, "ATK": 0.1, "CR": 0.1, "CD": 0.1}
DAMAGE_TANK_STAT_WEIGHTS = {"HP": 1.0, "DEF": 1.0, "ATK": 1.0, "CR": 1.0, "CD": 1.0, "SPD": 0.3, "RES": 0.2, "ACC": 0.2}


@dataclass(frozen=True)
class OpeningTurnEffect:
    atb_boost_pct: float = 0.0
    applies_spd_buff: bool = False
    include_caster: bool = True
    # ATB fill on one ally (e.g. Nezuko S3) instead of the whole team, aimed at target_uid.
    single_target: bool = False
    target_uid: int = 0


def effective_spd_buff_pct_for_unit(spd_buff_increase_pct: float, base_spd_buff_pct: float = DEFAULT_SPD_BUFF_PCT) -> float:
    return float(base_spd_buff_pct) * (1.0 + max(0.0, float(spd_buff_increase_pct or 0.0)) / 100.0)


def _spd_buff_increase_pct_by_unit(artifacts_by_unit: Dict[int, Dict[int, int]], artifact_lookup) -> Dict[int, float]:
    out: Dict[int, float] = {}
    for uid, by_type in (artifacts_by_unit or {}).items():
        total = 0.0
        for aid in (by_type or {}).values():
            art = artifact_lookup.get(int(aid or 0))
            for sec in (getattr(art, "sec_effects", None) or []):
                if sec and len(sec) >= 2 and int(sec[0] or 0) == SPD_BUFF_INCREASE_EFFECT_ID:
                    total += float(sec[1] or 0.0)
        out[int(uid)] = total
    return out


@dataclass
class OffOptimizerRequest:
    unit_ids: List[int]
    pool_mode: str = "siege"
    strategy: str = STRATEGY_FIRST_TURN
    expected_opening_order: List[int] = field(default_factory=list)
    unit_turn_order: Dict[int, int] = field(default_factory=dict)
    unit_spd_leader_bonus_flat: Dict[int, int] = field(default_factory=dict)
    unit_leader_stat_bonus: Dict[int, Dict[str, int]] = field(default_factory=dict)
    turn_effects_by_unit: Dict[int, OpeningTurnEffect] = field(default_factory=dict)
    unit_archetype_by_uid: Dict[int, str] = field(default_factory=dict)
    unit_role_by_uid: Dict[int, str] = field(default_factory=dict)  # the user's own choices, see ROLE_CHOICES
    unit_artifact_hints_by_uid: Dict[int, Dict[str, object]] = field(default_factory=dict)
    workers: int = 8
    time_limit_per_unit_s: float = 5.0
    pass_count: int = 3
    quality_profile: str = "gpu_combo"
    broken_set_excluded_set_ids: set[int] = field(default_factory=set)
    is_cancelled: object | None = None
    register_solver: object | None = None
    progress_callback: object | None = None


@dataclass(frozen=True)
class MirrorTurn:
    side: str
    unit_id: int
    tick: int
    atb_pct: float


@dataclass
class MirrorTuneResult:
    ok: bool
    message: str
    observed_order: List[str] = field(default_factory=list)
    offense_first_round: List[int] = field(default_factory=list)
    first_cut_by_uid: int = 0
    recommended_min_speed_by_uid: Dict[int, int] = field(default_factory=dict)
    turns: List[MirrorTurn] = field(default_factory=list)


@dataclass
class OffOptimizerResult:
    ok: bool
    message: str
    optimization: GreedyResult
    # None for LONG_FIGHT_STRATEGIES: there is no opening race to check.
    mirror_tune: MirrorTuneResult | None
    strategy: str = STRATEGY_FIRST_TURN


def _unique_unit_ids(unit_ids: List[int]) -> List[int]:
    out: List[int] = []
    seen: set[int] = set()
    for uid in unit_ids or []:
        ui = int(uid or 0)
        if ui <= 0 or ui in seen:
            continue
        seen.add(int(ui))
        out.append(int(ui))
        if len(out) >= OFF_OPTIMIZER_MAX_TEAM_SIZE:
            break
    return out


def _expected_order(presets: BuildStore, unit_ids: List[int]) -> List[int]:
    indexed: List[tuple[int, int, int]] = []
    for pos, uid in enumerate(unit_ids or []):
        builds = presets.get_unit_builds(OFF_OPTIMIZER_MODE, int(uid))
        b0 = builds[0] if builds else Build.default_any()
        turn = int(getattr(b0, "turn_order", 0) or 0)
        opt = int(getattr(b0, "optimize_order", 0) or 0)
        key = int(turn or opt or 0)
        indexed.append((key, int(pos), int(uid)))
    with_order = [row for row in indexed if int(row[0]) > 0]
    without_order = [row for row in indexed if int(row[0]) <= 0]
    with_order.sort(key=lambda row: (int(row[0]), int(row[1])))
    without_order.sort(key=lambda row: int(row[1]))
    return [int(uid) for _, _, uid in (with_order + without_order)]


def _result_by_uid(results: List[GreedyUnitResult]) -> Dict[int, GreedyUnitResult]:
    return {int(r.unit_id): r for r in (results or []) if int(getattr(r, "unit_id", 0) or 0) > 0}


def _side_label(side: str, uid: int) -> str:
    return f"{side}:{int(uid)}"


def _simulate_mirror_opening(
    expected_order: List[int],
    speed_by_uid: Dict[int, int],
    turn_effects_by_unit: Dict[int, OpeningTurnEffect],
    spd_buff_increase_pct_by_unit: Dict[int, float] | None = None,
    max_actions: int = 24,
    atb_gain_per_tick_pct: float = 7.0,
) -> List[MirrorTurn]:
    order = [int(uid) for uid in (expected_order or []) if int(uid) > 0 and int(speed_by_uid.get(int(uid), 0) or 0) > 0]
    units: List[tuple[str, int]] = [("off", uid) for uid in order] + [("def", uid) for uid in order]
    if not units:
        return []
    atb = {_side_label(side, uid): 0.0 for side, uid in units}
    spd_buff_active = {_side_label(side, uid): False for side, uid in units}
    acted_once = {_side_label(side, uid): False for side, uid in units}
    side_pos = {"off": 0, "def": 1}
    position = {_side_label(side, uid): (side_pos[side], idx) for idx, (side, uid) in enumerate(units)}
    buff_inc = {int(uid): float(v) for uid, v in dict(spd_buff_increase_pct_by_unit or {}).items()}
    gain_ratio = float(atb_gain_per_tick_pct) / 100.0
    turns: List[MirrorTurn] = []
    current_tick = 0
    effects = turn_effects_by_unit or {}

    def _gain(label: str, uid: int) -> float:
        speed = float(int(speed_by_uid.get(int(uid), 0) or 0))
        if speed <= 0.0:
            return 0.0
        mult = 1.0
        if bool(spd_buff_active.get(label, False)):
            mult += effective_spd_buff_pct_for_unit(buff_inc.get(int(uid), 0.0)) / 100.0
        return float(gain_ratio * speed * mult)

    for _ in range(max(24, int(max_actions) * 20)):
        if len(turns) >= int(max_actions):
            break
        gains = {_side_label(side, uid): _gain(_side_label(side, uid), uid) for side, uid in units}
        ticks_needed: Dict[str, int] = {}
        for side, uid in units:
            label = _side_label(side, uid)
            if bool(acted_once.get(label, False)):
                ticks_needed[label] = 10**9
                continue
            gain = float(gains.get(label, 0.0))
            if gain <= 0.0:
                ticks_needed[label] = 10**9
                continue
            remain = max(0.0, 100.0 - float(atb.get(label, 0.0)))
            # The off optimizer mirrors the tick-bracket calculator view: after
            # one unit acts, other already-ready units are resolved on the next
            # tick, so opening buffs/boosts can change the visible first round.
            ticks_needed[label] = 1 if remain <= 0.0 else int(ceil(remain / gain))
        min_ticks = min(ticks_needed.values()) if ticks_needed else 10**9
        if min_ticks >= 10**9:
            break
        current_tick += min_ticks
        if min_ticks > 0:
            for label, gain in gains.items():
                atb[label] = float(atb.get(label, 0.0) + (gain * float(min_ticks)))
        ready = [
            label
            for label in atb
            if not bool(acted_once.get(label, False)) and float(atb.get(label, 0.0)) >= 100.0 - 1e-9
        ]
        if not ready:
            continue
        actor = max(
            ready,
            key=lambda label: (
                float(atb.get(label, 0.0)),
                float(gains.get(label, 0.0)),
                -int(position.get(label, (9, 999))[0]),
                -int(position.get(label, (9, 999))[1]),
            ),
        )
        side, uid_text = actor.split(":", 1)
        uid = int(uid_text)
        turns.append(MirrorTurn(side, uid, current_tick, atb[actor]))
        acted_once[actor] = True
        atb[actor] = max(0.0, float(atb.get(actor, 0.0)) - 100.0)
        effect = effects.get(uid)
        if effect is None:
            continue
        boost = max(0.0, float(effect.atb_boost_pct or 0.0))
        boosted = set(order)
        if effect.single_target:
            # The fill goes to its target, or to the next ally in the order if that one already moved.
            waiting = [a for a in order if not acted_once.get(_side_label(side, a), False)]
            target = int(effect.target_uid) if int(effect.target_uid) in waiting else (waiting[0] if waiting else 0)
            boosted = {target} if target else set()
        for ally in order:
            if ally == uid and not effect.include_caster:
                continue
            label = _side_label(side, ally)
            if ally in boosted:
                atb[label] += boost
            if effect.applies_spd_buff:
                spd_buff_active[label] = True
    return turns


def evaluate_mirror_tune(
    expected_order: List[int],
    results: List[GreedyUnitResult],
    turn_effects_by_unit: Dict[int, OpeningTurnEffect],
    artifact_lookup,
) -> MirrorTuneResult:
    order = [int(uid) for uid in (expected_order or []) if int(uid) > 0]
    by_uid = _result_by_uid(results)
    speed_by_uid = {int(uid): int(by_uid[int(uid)].final_speed or 0) for uid in order if int(uid) in by_uid}
    if len(order) < 1 or len(speed_by_uid) != len(order):
        return MirrorTuneResult(False, "Off-Optimizer: not all selected units have a valid result.")
    artifacts_by_unit = {
        int(uid): dict((by_uid[int(uid)].artifacts_by_type or {}))
        for uid in order
        if int(uid) in by_uid
    }
    buff_inc = _spd_buff_increase_pct_by_unit(artifacts_by_unit, dict(artifact_lookup or {}))
    turns = _simulate_mirror_opening(
        expected_order=order,
        speed_by_uid=speed_by_uid,
        turn_effects_by_unit=dict(turn_effects_by_unit or {}),
        spd_buff_increase_pct_by_unit=buff_inc,
        max_actions=max(6, len(order) * 2),
    )
    observed = [_side_label(turn.side, turn.unit_id) for turn in turns]
    off_round: List[int] = []
    first_cut = 0
    for turn in turns:
        if turn.side == "off":
            if turn.unit_id not in off_round:
                off_round.append(turn.unit_id)
            if len(off_round) >= len(order):
                break
        else:
            first_cut = turn.unit_id
            break

    # Every offense unit moves before the mirror's first turn; a fill may change their order.
    ok = len(off_round) == len(order)
    rec: Dict[int, int] = {}
    if not ok:
        # Conservative repair hint: speed up the first missing/offending unit first.
        # A filled unit moves on its fill, so speeding it up fixes nothing.
        filled = {e.target_uid for e in (turn_effects_by_unit or {}).values() if e.single_target and float(e.atb_boost_pct) >= 100.0}
        missing = [uid for uid in order if uid not in off_round and uid not in filled]
        target = int(missing[0]) if missing else 0
        cur = int(speed_by_uid.get(int(target), 0) or 0)
        if cur > 0:
            rec[int(target)] = int(cur + 3)
    return MirrorTuneResult(
        ok=bool(ok),
        message="Mirror tune ok." if ok else "Mirror tune failed: enemy mirror cut before all offense units moved.",
        observed_order=observed,
        offense_first_round=off_round,
        first_cut_by_uid=int(first_cut),
        recommended_min_speed_by_uid=rec,
        turns=turns,
    )


def fast_enough_speeds(
    order: List[int], opener_speeds: Dict[int, int], effects: Dict[int, OpeningTurnEffect]
) -> Dict[int, int]:
    """Lowest speeds at which the units after the openers still move before an equally fast enemy.

    A unit that the opening cannot pull through (e.g. without any boost in the team) gets none.
    """
    rest = [uid for uid in order if uid not in opener_speeds]
    fast = min(opener_speeds.values(), default=0)
    while rest and fast > len(rest):
        speeds = {**opener_speeds, **{uid: fast - 1 - i for i, uid in enumerate(rest)}}
        team = [uid for uid in order if uid in speeds]

        def all_move_first() -> bool:
            turns = _simulate_mirror_opening(team, speeds, effects, max_actions=len(team))
            return len(turns) == len(team) and all(turn.side == "off" for turn in turns)

        if all_move_first():
            for uid in reversed(rest):
                while speeds[uid] > 1 and all_move_first():
                    speeds[uid] -= 1
                if not all_move_first():
                    speeds[uid] += 1
            return {uid: speeds[uid] for uid in rest}
        rest.pop()
    return {}


def _chosen_role(req: OffOptimizerRequest, uid: int) -> str:
    """The role the user picked for the unit, "" for automatic."""
    role = str(req.unit_role_by_uid.get(int(uid), "") or "")
    return role if role in ROLE_CHOICES.get(str(req.strategy or "").strip().lower(), ()) else ""


def _openers(order: List[int], req: OffOptimizerRequest) -> List[int]:
    """Who races for the first turn: whoever boosts the team, unless the user chose otherwise."""
    chosen = {uid: _chosen_role(req, uid) for uid in order}
    openers = [uid for uid in order if chosen[uid] == "opener" or (not chosen[uid] and uid in req.turn_effects_by_unit)]
    if not openers and str(req.strategy or "").strip().lower() == STRATEGY_FIRST_TURN_DAMAGE:
        return [uid for uid in order if not chosen[uid]][:1]  # nobody boosts: the first in the order
    return openers


def _team_has_spd_buff_by_uid(order: List[int], effects: Dict[int, OpeningTurnEffect]) -> Dict[int, bool]:
    has_before = False
    out: Dict[int, bool] = {}
    for uid in order:
        out[int(uid)] = bool(has_before)
        effect = dict(effects or {}).get(int(uid))
        if effect is not None and bool(effect.applies_spd_buff):
            has_before = True
    return out


def _is_attacker(account: AccountData, req: OffOptimizerRequest, uid: int) -> bool:
    if chosen := _chosen_role(req, uid):
        return chosen == "damage"
    archetype = str((req.unit_archetype_by_uid or {}).get(int(uid), "") or "")
    if str(req.strategy or "").strip().lower() == STRATEGY_BRUISER and archetype:
        return archetype.lower() != "support"  # bruisers are often HP or DEF types
    unit = account.units_by_id.get(int(uid))
    return unit is not None and _is_attack_type_unit(
        int(unit.base_con or 0) * 15, int(unit.base_atk or 0), int(unit.base_def or 0),
        archetype=archetype,
    )


def aim_single_target_fills(
    account: AccountData, req: OffOptimizerRequest, order: List[int]
) -> Dict[int, OpeningTurnEffect]:
    """Opening effects with single-target fills aimed like a player would: at the damage dealer
    (else the next unit after the caster)."""
    attackers = [uid for uid in order if _is_attacker(account, req, uid)]
    out: Dict[int, OpeningTurnEffect] = {}
    for uid, effect in dict(req.turn_effects_by_unit or {}).items():
        if effect.single_target and not effect.target_uid:
            others = [u for u in order if u != int(uid)]
            after = order[order.index(int(uid)) + 1:] if int(uid) in order else []
            target = next((u for u in attackers if u != int(uid)), (after or others or [0])[0])
            effect = replace(effect, target_uid=int(target))
        out[int(uid)] = effect
    return out


def strategy_build_focus(
    account: AccountData, req: OffOptimizerRequest, order: List[int]
) -> tuple[Dict[int, Dict[str, float]], Dict[int, int], Set[int]]:
    """Per-unit (stat weights, speed tiebreak, damage dealers) for the strategy; own build weights still win.

    First Turn: unchanged speed-first builds.
    Boosted Damage: openers (ATB boost / SPD buff) stay strictly speed-first; damage dealers count only
    expected damage (ATK, CD, CR up to 100), no efficiency or other stats.
    First Turn + Damage: the same, but everyone after the openers gets the speed to move before the enemy
    (fast_enough_speeds) and nobody races beyond that.
    Second Turn: no speed race, so speed is just a stat; damage dealers favour damage, everyone else HP/DEF/RES.
    Bruiser: everyone favours HP/DEF, damage dealers also damage and the others also speed.
    """
    strategy = str(req.strategy or STRATEGY_FIRST_TURN).strip().lower()
    weights: Dict[int, Dict[str, float]] = {}
    speed: Dict[int, int] = {}
    damage: Set[int] = set()
    if strategy not in (STRATEGY_BOOSTED_DAMAGE, STRATEGY_FIRST_TURN_DAMAGE, *LONG_FIGHT_STRATEGIES):
        return weights, speed, damage
    tuned = strategy == STRATEGY_FIRST_TURN_DAMAGE
    openers = _openers(order, req)
    for uid in order:
        attack = _is_attacker(account, req, uid)
        if strategy == STRATEGY_SECOND_TURN:
            speed[int(uid)] = 0
            weights[int(uid)] = dict(DAMAGE_STAT_WEIGHTS if attack else TANK_STAT_WEIGHTS)
        elif strategy == STRATEGY_BRUISER:
            speed[int(uid)] = 0
            weights[int(uid)] = dict(DAMAGE_TANK_STAT_WEIGHTS if attack else FAST_TANK_STAT_WEIGHTS)
        elif int(uid) in openers:
            speed[int(uid)] = 1
        elif attack:
            damage.add(int(uid))
        elif tuned:
            speed[int(uid)] = 0
    return weights, speed, damage


def _speeds_of(results: List[GreedyUnitResult], uids: List[int]) -> Dict[int, int]:
    return {int(r.unit_id): int(r.final_speed or 0) for r in results if r.ok and int(r.unit_id) in uids}


def _filled_uids(effects: Dict[int, OpeningTurnEffect]) -> Set[int]:
    """Units that move on a full single-target ATB fill instead of their own speed."""
    return {int(e.target_uid) for e in effects.values() if e.single_target and float(e.atb_boost_pct) >= 100.0}


@dataclass(frozen=True)
class StrategyRole:
    """What the strategy builds a unit for, and which of its build settings count then."""

    name: str  # speed | opener | filled | support | damage | fast_enough_damage | survival | tank_fast | tank_damage
    stat_weights: Dict[str, float] = field(default_factory=dict)  # used for every stat the user leaves alone
    uses_weights: bool = True
    uses_tick: bool = True


def strategy_roles(account: AccountData, req: OffOptimizerRequest, order: List[int]) -> Dict[int, StrategyRole]:
    """Role of every unit; the solver and the build dialog both go by it."""
    strategy = str(req.strategy or "").strip().lower()
    tuned = strategy == STRATEGY_FIRST_TURN_DAMAGE
    weights, _speed, damage = strategy_build_focus(account, req, order)
    filled = _filled_uids(aim_single_target_fills(account, req, order))
    openers = _openers(order, req) if strategy in ROLE_CHOICES else []
    out: Dict[int, StrategyRole] = {}
    for uid in order:
        if uid in damage:  # only expected damage counts: neither weights nor a speed bracket
            name = "fast_enough_damage" if tuned and uid not in filled else "damage"
            out[uid] = StrategyRole(name, uses_weights=False, uses_tick=False)
        elif strategy in LONG_FIGHT_STRATEGIES:  # ticks of the opening race mean nothing
            attack = _is_attacker(account, req, uid)
            if strategy == STRATEGY_BRUISER:
                name = "tank_damage" if attack else "tank_fast"
            else:
                name = "damage" if attack else "survival"
            out[uid] = StrategyRole(name, weights[uid], uses_tick=False)
        elif uid in openers:
            out[uid] = StrategyRole("opener")
        elif tuned and uid not in filled:  # its speed is worked out
            out[uid] = StrategyRole("support", uses_tick=False)
        else:
            out[uid] = StrategyRole("filled" if uid in filled else "speed")
    return out


def _presets_that_count(presets: BuildStore, roles: Dict[int, StrategyRole]) -> BuildStore:
    """Copy of the off optimizer builds without the settings the strategy ignores (they stay saved)."""
    out = BuildStore()
    for uid, role in roles.items():
        out.set_unit_builds(OFF_OPTIMIZER_MODE, uid, [
            replace(b, spd_tick=b.spd_tick if role.uses_tick else 0, stat_weights=b.stat_weights if role.uses_weights else {})
            for b in presets.get_unit_builds(OFF_OPTIMIZER_MODE, uid)
        ])
    return out


def optimize_off_optimizer(account: AccountData, presets: BuildStore, req: OffOptimizerRequest) -> OffOptimizerResult:
    unit_ids = _unique_unit_ids(req.unit_ids)
    strategy = str(req.strategy or STRATEGY_FIRST_TURN).strip().lower()
    long_fight, tuned = strategy in LONG_FIGHT_STRATEGIES, strategy == STRATEGY_FIRST_TURN_DAMAGE
    if not unit_ids:
        empty = GreedyResult(False, "Off-Optimizer: no units selected.", [])
        return OffOptimizerResult(False, empty.message, empty, MirrorTuneResult(False, empty.message), req.strategy)
    order = [int(uid) for uid in (req.expected_opening_order or []) if int(uid) in set(unit_ids)]
    if not order:
        order = _expected_order(presets, unit_ids)
    turn_by_uid = dict(req.unit_turn_order or {})
    if tuned or strategy == STRATEGY_BRUISER:  # whoever is built for speed moves first
        first = _openers(order, req) if tuned else [uid for uid in order if not _is_attacker(account, req, uid)]
        order, turn_by_uid = first + [uid for uid in order if uid not in first], {}
    for idx, uid in enumerate(order):
        turn_by_uid.setdefault(int(uid), int(idx + 1))

    presets = _presets_that_count(presets, strategy_roles(account, req, order))
    artifact_lookup = {int(a.artifact_id): a for a in account.artifacts}
    focus_weights, focus_speed, damage_uids = strategy_build_focus(account, req, order)
    effects = aim_single_target_fills(account, req, order)
    # A fully filled unit moves on the fill, not on its speed: it must not cap the units after it.
    # Neither may a damage dealer in front of a faster unit, it is slow on purpose.
    # In a long fight the fill is on cooldown after one round, there the turn order holds for everyone.
    filled = set() if long_fight else _filled_uids(effects)
    last_fast = max((i for i, uid in enumerate(order) if uid not in damage_uids), default=-1)
    uncapped = filled | (damage_uids & set(order[:last_fast + 1]))
    if tuned:
        uncapped = filled
    speed_turns = {int(uid): int(t) for uid, t in turn_by_uid.items() if int(uid) not in uncapped}
    openers = _openers(order, req)
    # The openers take the fastest runes, then the damage dealers pick, the last turn first: every earlier
    # turn only has to stay above it. The others fit in around them.
    rest = sorted((u for u in reversed(order) if u not in openers), key=lambda u: u not in damage_uids)
    solve_rank = {uid: i for i, uid in enumerate(openers + rest, 1)} if tuned else None
    for uid in filled | damage_uids:  # their speed gets no priority (SPD still counts as a normal stat)
        focus_speed[int(uid)] = 0
    floors: Dict[int, int] = {}
    unreachable: Set[int] = set()  # units that cannot be built with the speed they would need
    best_result: GreedyResult | None = None
    best_tune: MirrorTuneResult | None = None
    best_key: tuple[int, bool] | None = None
    max_attempts = 1 if long_fight else 4
    base_req = GreedyRequest(
        mode=OFF_OPTIMIZER_MODE,
        equipped_rune_mode=req.pool_mode,
        unit_ids_in_order=order,
        time_limit_per_unit_s=float(req.time_limit_per_unit_s),
        workers=int(req.workers or 1),
        multi_pass_enabled=bool(int(req.pass_count or 1) > 1),
        multi_pass_count=max(1, int(req.pass_count or 1)),
        multi_pass_strategy="greedy_refine",
        quality_profile=str(req.quality_profile or "gpu_combo"),
        progress_callback=req.progress_callback,
        is_cancelled=req.is_cancelled,
        register_solver=req.register_solver,
        enforce_turn_order=True,
        unit_team_index={int(uid): 0 for uid in order},
        unit_team_turn_order=speed_turns,
        unit_solve_rank=solve_rank,
        unit_spd_leader_bonus_flat=dict(req.unit_spd_leader_bonus_flat or {}),
        unit_leader_stat_bonus=dict(req.unit_leader_stat_bonus or {}),
        unit_stat_weights_by_uid=(dict(focus_weights) or None),
        unit_speed_tiebreak_weight=(dict(focus_speed) or None),
        unit_damage_focus_uids=(set(damage_uids) or None),
        unit_archetype_by_uid=dict(req.unit_archetype_by_uid or {}),
        unit_artifact_hints_by_uid=dict(req.unit_artifact_hints_by_uid or {}),
        unit_team_has_spd_buff_by_uid=_team_has_spd_buff_by_uid(order, effects),
        broken_set_excluded_set_ids=set(req.broken_set_excluded_set_ids or set()),
    )
    def needed_speeds(opener_speeds: Dict[int, int]) -> Dict[int, int]:
        out = {**fastest, **fast_enough_speeds(order, opener_speeds, effects)}
        below = 0
        for uid in reversed(order):  # each turn above the next one, or the later one would find no room below it
            if uid in out and uid in speed_turns and uid not in fastest:
                out[uid] = below = max(out[uid], below + 1)
        return {uid: speed for uid, speed in out.items() if uid not in unreachable}

    if tuned:
        # Only the openers' speed says how fast the others have to be, so they are built alone first.
        alone = optimize_gpu_combo(account, presets, replace(base_req, unit_ids_in_order=openers, progress_callback=None))
        fastest = _speeds_of(alone.results, openers)
        floors = needed_speeds(fastest)
    for attempt in range(max_attempts):
        if req.is_cancelled and req.is_cancelled():
            break
        greedy_req = replace(base_req, unit_min_final_speed=(dict(floors) or None))
        result = optimize_greedy(account, presets, greedy_req)
        if long_fight:
            best_result = result
            break
        if req.is_cancelled and req.is_cancelled() and best_result is not None:
            break
        tune = evaluate_mirror_tune(order, result.results, effects, artifact_lookup)
        key = (sum(1 for r in (result.results or []) if r.ok), bool(tune.ok))
        if best_key is not None and (key < best_key or (key == best_key and strategy == STRATEGY_BOOSTED_DAMAGE)):
            # The speed floors made it worse (e.g. a unit cannot reach its floor), or cost
            # damage without winning the opening: keep the previous result.
            break
        best_result, best_tune, best_key = result, tune, key
        if tuned:
            # A unit that cannot be that fast goes without; the others follow the openers they really got.
            unreachable |= {int(r.unit_id) for r in result.results if not r.ok}
            wanted = needed_speeds(_speeds_of(result.results, openers) or fastest)
            if all(key) and key[0] == len(order) or wanted == floors:
                break
            floors = wanted
            base_req.unit_team_turn_order = {uid: turn for uid, turn in speed_turns.items() if uid not in unreachable}
            continue
        if tune.ok or strategy == STRATEGY_BOOSTED_DAMAGE:
            # Boosted Damage accepts the greedy damage result unless the mirror check
            # can be repaired by cheap speed floors in the first retry.
            if tune.ok or attempt >= 1:
                break
        max_speed_by_uid = {int(r.unit_id): int(getattr(r, "max_speed", 0) or 0) for r in (result.results or [])}
        rec = {
            int(uid): int(floor)
            for uid, floor in dict(tune.recommended_min_speed_by_uid or {}).items()
            # A floor above the unit's reachable maximum can only fail: skip the whole re-run.
            if not (0 < max_speed_by_uid.get(int(uid), 0) < int(floor))
        }
        if not rec:
            break
        changed = False
        for uid, floor in rec.items():
            old = int(floors.get(int(uid), 0) or 0)
            if int(floor) > old:
                floors[int(uid)] = int(floor)
                changed = True
        if not changed:
            break
    final_result = best_result or GreedyResult(False, "Off-Optimizer: no result.", [])
    if long_fight:
        return OffOptimizerResult(bool(final_result.ok), str(final_result.message), final_result, None, strategy)
    final_tune = best_tune or MirrorTuneResult(False, "Off-Optimizer: mirror tune not evaluated.")
    ok = bool(final_result.ok) and (bool(final_tune.ok) or strategy == STRATEGY_BOOSTED_DAMAGE)
    msg = final_tune.message if final_result.ok else final_result.message
    return OffOptimizerResult(bool(ok), str(msg), final_result, final_tune, strategy)
