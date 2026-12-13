"""Smart optimizer: a few CP-SAT passes that each build the units one after another.

Every pass sees the whole rune pool (all runes from +12, see ``_allowed_runes_for_mode``).
Later passes reorder the units, soften build priorities, prefer other set options and steer away
from the previous solution; the best pass by ``_evaluate_pass_score`` wins.
"""
from __future__ import annotations

import time
from typing import List, Optional, Tuple

from desktop_app.domain.models import AccountData
from desktop_app.domain.presets import BuildStore
from desktop_app.engine.greedy_optimizer import (
    DEFAULT_BUILD_PRIORITY_PENALTY,
    REFINE_SAME_ARTIFACT_PENALTY,
    REFINE_SAME_RUNE_PENALTY,
    SET_OPTION_PREFERENCE_BONUS,
    GreedyRequest,
    GreedyResult,
    GreedyUnitResult,
    _allowed_runes_for_mode,
    _build_pass_orders,
    _evaluate_pass_score,
    _run_pass_with_profile,
)
from desktop_app.i18n import tr

# A 4th pass was measured (2026-12, 15-unit siege): +7 s, KPI changes within run-to-run noise.
PASS_COUNT = 3


def optimize_gpu_combo(account: AccountData, presets: BuildStore, req: GreedyRequest) -> GreedyResult:
    unit_ids = [int(u) for u in (req.unit_ids_in_order or [])]
    if not unit_ids:
        return GreedyResult(False, tr("opt.no_units"), [])
    started = time.perf_counter()
    req_time = max(0.4, float(req.time_limit_per_unit_s or 1.0))
    time_budget_s = req_time * len(unit_ids) * 4.0
    pass_time = max(0.5, req_time * 0.7)
    speed_slack = max(1, int(getattr(req, "speed_slack_for_quality", 2) or 2))
    pool_size = len(_allowed_runes_for_mode(account, req, unit_ids))

    best_results: Optional[List[GreedyUnitResult]] = None
    best_score: Optional[Tuple[int, ...]] = None
    passes = 0
    for pass_idx, order in enumerate(_build_pass_orders(unit_ids, PASS_COUNT)):
        if (req.is_cancelled and req.is_cancelled()) or time.perf_counter() - started > time_budget_s:
            break
        refine = {}
        if pass_idx > 0:
            refine = dict(
                set_option_preference_offset_base=pass_idx,
                set_option_preference_bonus=SET_OPTION_PREFERENCE_BONUS,
                avoid_solution_by_unit={int(r.unit_id): r for r in (best_results or []) if r.ok} or None,
                avoid_same_rune_penalty=REFINE_SAME_RUNE_PENALTY,
                avoid_same_artifact_penalty=REFINE_SAME_ARTIFACT_PENALTY,
            )
        results = _run_pass_with_profile(
            account=account,
            presets=presets,
            req=req,
            unit_ids=order,
            time_limit_per_unit_s=pass_time,
            speed_hard_priority=pass_idx == 0,
            build_priority_penalty=max(40, DEFAULT_BUILD_PRIORITY_PENALTY - pass_idx * 30),
            objective_mode="efficiency",
            speed_slack_for_quality=speed_slack,
            **refine,
        )
        passes += 1
        if results:
            score = _evaluate_pass_score(account, req, results)
            if best_score is None or score > best_score:
                best_score, best_results = score, results
        if req.progress_callback:
            try:
                req.progress_callback(pass_idx + 1, PASS_COUNT)
            except Exception:
                pass

    if best_results is None:
        cancelled = bool(req.is_cancelled and req.is_cancelled())
        return GreedyResult(False, tr("opt.cancelled" if cancelled else "opt.partial_fail"), [])
    ok_all = all(r.ok for r in best_results)
    msg = tr(
        "opt.smart_done",
        prefix=tr("opt.ok") if ok_all else tr("opt.partial_fail"),
        passes=passes,
        total=PASS_COUNT,
        runes=pool_size,
        seconds=f"{time.perf_counter() - started:.1f}",
    )
    return GreedyResult(ok_all, msg, best_results)
