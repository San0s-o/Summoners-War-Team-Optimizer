from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from PySide6.QtWidgets import QMessageBox

from desktop_app.domain.optimization_store import SavedUnitResult
from desktop_app.engine.greedy_optimizer import GreedyUnitResult
from desktop_app.i18n import tr
from desktop_app.services.cloud_learning_service import upload_saved_optimization
from desktop_app.ui.dialogs.optimize_result_dialog import OptimizeResultDialog
from desktop_app.ui.main_window_sections.optimizer_context import off_leader_uid, off_rune_mode


def show_optimize_results(
    window,
    title: str,
    summary: str,
    results: List[GreedyUnitResult],
    unit_team_index: Optional[Dict[int, int]] = None,
    unit_display_order: Optional[Dict[int, int]] = None,
    mode: str = "",
    teams: Optional[List[List[int]]] = None,
    team_header_by_index: Optional[Dict[int, str]] = None,
    group_size: int = 3,
) -> None:
    if not window.account:
        QMessageBox.warning(window, tr("result.title_siege"), tr("dlg.load_import_first"))
        return
    deck_mode = "siege" if mode in ("siege", "guild", "wgb") else str(mode or "")
    if mode == "off_optimizer":
        deck_mode = off_rune_mode(window)
    # what every monster wears right now in this mode's deck: to compare with, and to know whom to take an item from
    account, uids = window.account, [int(r.unit_id) for r in results]
    before_runes = {uid: {int(r.slot_no): r.rune_id for r in account.equipped_runes_for(uid, deck_mode)} for uid in uids}
    before_artifacts = {uid: {k: a.artifact_id for k, a in account.equipped_artifacts_for(uid, deck_mode).items()} for uid in uids}
    rune_owner = {int(i): int(uid) for uid, ids in account.rune_equip_for_mode(deck_mode).items() for i in ids}
    artifact_owner = {int(i): int(uid) for uid, ids in account.artifact_equip_for_mode(deck_mode).items() for i in ids}
    prev_result_mode_ctx = getattr(window, "_result_mode_context", "")
    window._result_mode_context = str(mode or "").strip().lower()
    mode_key = str(mode or "").strip().lower()
    try:
        dlg = OptimizeResultDialog(
            window,
            title,
            summary,
            results,
            before_runes=before_runes,
            before_artifacts=before_artifacts,
            rune_owner=rune_owner,
            artifact_owner=artifact_owner,
            leader_uid_fn=lambda ids: off_leader_uid(window, ids) if mode_key == "off_optimizer" else ids[0],
            unit_team_index=unit_team_index,
            unit_display_order=unit_display_order,
            team_header_by_index=team_header_by_index,
            group_size=group_size,
        )
        dlg.exec()
    finally:
        window._result_mode_context = prev_result_mode_ctx

    if dlg.saved and mode and teams:
        ts = datetime.now().strftime("%d.%m.%Y %H:%M")
        name = tr("result.opt_name", mode=mode.upper(), ts=ts)
        saved_results: List[SavedUnitResult] = []
        for result in results:
            if result.ok and result.runes_by_slot:
                saved_results.append(SavedUnitResult(
                    unit_id=result.unit_id,
                    runes_by_slot=dict(result.runes_by_slot),
                    artifacts_by_type=dict(result.artifacts_by_type or {}),
                    final_speed=result.final_speed,
                ))
        off = dict(
            leaders=[off_leader_uid(window, team) for team in teams], pool=window.off_pool_mode, deck=window.off_deck,
        ) if mode_key == "off_optimizer" else {}
        saved_opt = window.opt_store.upsert(mode, name, teams, saved_results, **off)
        window.opt_store.save(window.opt_store_path)
        try:
            upload_saved_optimization(
                optimization_id=str(saved_opt.id),
                mode=str(saved_opt.mode),
                payload_json={
                    "schema_version": 1,
                    "optimization_id": str(saved_opt.id),
                    "name": str(saved_opt.name),
                    "mode": str(saved_opt.mode),
                    "teams": [[int(uid) for uid in team] for team in (saved_opt.teams or [])],
                    "results": [
                        {
                            "unit_id": int(r.unit_id),
                            "runes_by_slot": {str(k): int(v) for k, v in dict(r.runes_by_slot or {}).items()},
                            "artifacts_by_type": {str(k): int(v) for k, v in dict(r.artifacts_by_type or {}).items()},
                            "final_speed": int(r.final_speed or 0),
                        }
                        for r in (saved_opt.results or [])
                    ],
                    "timestamp": str(saved_opt.timestamp),
                    "created_at": str(saved_opt.timestamp),
                    "updated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "source": {
                        "device_type": "desktop",
                    },
                },
            )
        except Exception:
            # Cloud sync is best-effort. Local save must still succeed.
            pass
        window._refresh_saved_opt_combo(mode)
