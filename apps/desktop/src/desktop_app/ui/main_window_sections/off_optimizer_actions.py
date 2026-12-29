from __future__ import annotations

import json
from html import escape
from pathlib import Path
from typing import Dict, List, Tuple

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

from desktop_app.domain.optimization_store import SavedOptimization, SavedUnitResult
from desktop_app.engine.off_optimizer import (
    OFF_OPTIMIZER_MAX_TEAM_SIZE,
    OFF_OPTIMIZER_MODE,
    MirrorTurn,
    OpeningTurnEffect,
    STRATEGY_BOOSTED_DAMAGE,
    STRATEGY_FIRST_TURN,
    OffOptimizerRequest,
    optimize_off_optimizer,
)
from desktop_app.i18n import tr
from desktop_app.ui import theme
from desktop_app.ui.dialogs.build_dialog import BuildDialog
from desktop_app.ui.dpi import dp
from desktop_app.ui.toast import show_toast
from desktop_app.ui.widgets import chips
from desktop_app.ui.widgets.content_tile import ContentTile
from desktop_app.ui.widgets.unit_slot_card import element_colour
from desktop_app.ui.main_window_sections import optimizer_context as ctx


def _selection_path(window) -> Path:
    return Path(window.config_dir) / "off_optimizer_selection.json"


# Content tiles by group: (key, equipment pool, tile colour). Labels: "off.content_<key>".
_CONTENT_GROUPS = (
    ("off.group_arena", (
        ("arena_off", "arena", "#8a3444"),
        ("arena_def", "arena", "#8a4310"),
        ("server_def", "arena", "#15705f"),
    )),
    ("off.group_guild", (
        ("siege_off", "siege", "#86590a"),
        ("siege_def", "siege", "#6f6408"),
        ("wgb_off", "wgb", "#2c578c"),
    )),
)
_POOL_BY_CONTENT = {key: pool for _group, tiles in _CONTENT_GROUPS for key, pool, _colour in tiles}
_DEFAULT_CONTENT = "siege_off"


def _team_size(ids: List[int]) -> int:
    return max(3, len(ids))


def _turn_effects_with_defaults(window, ids: List[int]) -> Dict[int, Dict[str, object]]:
    """Saved per-unit opening effects; units never configured fall back to their skill data."""
    saved = dict(getattr(window, "off_optimizer_turn_effects", {}) or {})
    caps = ctx.effect_capabilities_by_unit(window, ids)
    out: Dict[int, Dict[str, object]] = {}
    for uid in ids:
        cap = dict(caps.get(int(uid), {}) or {})
        if int(uid) in saved:
            out[int(uid)] = dict(saved[int(uid)] or {})
        else:
            out[int(uid)] = {
                "applies_spd_buff": bool(cap.get("has_spd_buff", False)),
                "atb_boost_pct": float(cap.get("max_atb_boost_pct", 0) or 0) if cap.get("has_atb_boost") else 0.0,
                "include_caster": True,
            }
        out[int(uid)]["single_target"] = bool(cap.get("atb_boost_single_target", False))
    return out


def collect_off_optimizer_unit_ids(window) -> List[int]:
    out: List[int] = []
    seen: set[int] = set()
    for cmb in list(getattr(window, "off_optimizer_combos", []) or []):
        uid = int(cmb.currentData() or 0)
        if uid <= 0 or uid in seen:
            continue
        seen.add(int(uid))
        out.append(int(uid))
    return out


def _units_for_action(window) -> List[int]:
    ids = collect_off_optimizer_unit_ids(window)
    if not ids:
        QMessageBox.warning(window, tr("off.title"), tr("off.need_unit"))
    elif len(ids) >= OFF_OPTIMIZER_MAX_TEAM_SIZE and window.off_pool_mode != "arena":
        # 4-unit offenses only exist in Arena.
        set_content(window, "arena_off")
    return ids


def _leader_bonus(window, ids: List[int]) -> Dict[int, int]:
    return ctx.speed_leader_bonus_map(
        window,
        ids,
        leader_uid=int(getattr(window, "off_optimizer_speed_lead_uid", 0) or 0),
        lead_pct_override=int(getattr(window, "off_optimizer_speed_lead_pct", 0) or 0),
        pool_mode=window.off_pool_mode,
    )


def _short_name(window, uid: int) -> str:
    unit = window.account.units_by_id.get(int(uid)) if window.account else None
    return window.monster_db.name_for(int(unit.unit_master_id)) if unit is not None else str(uid)


def _result_summary(window, ids: List[int], results, tune, strategy: str) -> Tuple[str, bool]:
    """One short status line plus whether the run reached its goal."""
    ok_ids = {int(r.unit_id) for r in results if r.ok}
    parts = [tr("off.built", ok=len(ok_ids), total=len(ids))]
    missing = [uid for uid in ids if int(uid) not in ok_ids]
    if missing:
        parts.append(tr("off.not_built", names=", ".join(_short_name(window, uid) for uid in missing)))
        return " · ".join(parts), False
    if tune is None:  # Second Turn: no mirror check
        return parts[0], True
    strategy_key = str(strategy or "").strip().lower()
    if tune.ok:
        parts.append(tr("off.turn_ok"))
        return " · ".join(parts), True
    name = _short_name(window, int(tune.first_cut_by_uid)) if int(tune.first_cut_by_uid or 0) > 0 else "?"
    if strategy_key == STRATEGY_BOOSTED_DAMAGE:
        parts.append(tr("off.mirror_cut_accepted", name=name))
        return " · ".join(parts), True
    parts.append(tr("off.mirror_cut", name=name))
    return " · ".join(parts), False


def _opening_turn_text(window, turn: MirrorTurn) -> str:
    return tr(
        "off.opening_turn",
        tick=turn.tick,
        side=tr("off.side_off" if turn.side == "off" else "off.side_mirror"),
        name=_short_name(window, turn.unit_id),
        atb=f"{turn.atb_pct:.1f}",
    )


def refresh_opening_turns(window) -> None:
    tune = window.off_optimizer_tune
    label = window.off_optimizer_opening
    turns = tune.turns if tune else []
    label.setVisible(bool(turns))
    if not turns:
        label.clear()
        return
    entries = []
    for turn in turns:
        color = theme.C["accent" if turn.side == "off" else "orange"]
        entries.append(f'<span style="color: {color}">{escape(_opening_turn_text(window, turn))}</span>')
    label.setText(f"<b>{escape(tr('off.last_opening_title'))}</b><br>" + " &nbsp;→&nbsp; ".join(entries))


def clear_result_preview(window) -> None:
    window.off_optimizer_tune = None
    refresh_opening_turns(window)
    window.lbl_off_optimizer_validate.setToolTip("")
    window.off_optimizer_result_cards.render_from_selections(
        [], window.account, window.monster_db, window.assets_dir
    )


def _speed_lead_pct_by_uid(window, unit_ids: List[int]) -> Dict[int, int]:
    out: Dict[int, int] = {}
    if not window.account:
        return out
    for uid in [int(x) for x in (unit_ids or []) if int(x) > 0]:
        unit = window.account.units_by_id.get(int(uid))
        if unit is None:
            continue
        if window.off_pool_mode == "arena":
            pct = int(window.monster_db.rta_speed_lead_percent_for(int(unit.unit_master_id or 0)) or 0)
        else:
            pct = int(window.monster_db.speed_lead_percent_for(int(unit.unit_master_id or 0)) or 0)
        if pct > 0:
            out[int(uid)] = int(pct)
    return out


def save_state(window) -> None:
    try:
        payload = {
            "unit_ids": collect_off_optimizer_unit_ids(window),
            "content": window.off_content,
            "strategy": str(window.combo_off_optimizer_strategy.currentData() or STRATEGY_FIRST_TURN),
            "speed_lead_uid": int(getattr(window, "off_optimizer_speed_lead_uid", 0) or 0),
            "speed_lead_pct": int(getattr(window, "off_optimizer_speed_lead_pct", 0) or 0),
            "turn_effects": {
                str(uid): dict(cfg or {})
                for uid, cfg in dict(getattr(window, "off_optimizer_turn_effects", {}) or {}).items()
            },
        }
        path = _selection_path(window)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        return


def restore_state(window) -> None:
    try:
        path = _selection_path(window)
        if not path.exists():
            return
        raw = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        set_units(window, [int(uid) for uid in list(raw.get("unit_ids") or [])[:4] if int(uid or 0) > 0])
        # Files written before the content tiles only know the pool.
        pool = str(raw.get("pool_mode") or "siege")
        set_content(window, str(raw.get("content") or f"{pool}_off"))
        strategy = str(raw.get("strategy") or STRATEGY_FIRST_TURN)
        sidx = window.combo_off_optimizer_strategy.findData(strategy)
        if sidx >= 0:
            window.combo_off_optimizer_strategy.setCurrentIndex(sidx)
        window.off_optimizer_speed_lead_uid = int(raw.get("speed_lead_uid", 0) or 0)
        window.off_optimizer_speed_lead_pct = int(raw.get("speed_lead_pct", 0) or 0)
        effects: Dict[int, Dict[str, object]] = {}
        for uid, cfg in dict(raw.get("turn_effects") or {}).items():
            ui = int(uid or 0)
            if ui > 0 and isinstance(cfg, dict):
                effects[int(ui)] = dict(cfg)
        window.off_optimizer_turn_effects = effects
        refresh_team(window)
    except Exception:
        return


def set_units(window, ids: List[int]) -> None:
    for idx, cmb in enumerate(list(getattr(window, "off_optimizer_combos", []) or [])[:4]):
        uid = int(ids[idx]) if idx < len(ids) else 0
        pos = cmb.findData(uid)
        cmb.setCurrentIndex(pos if pos >= 0 else 0)
        if hasattr(cmb, "_sync_line_edit_to_current"):
            cmb._sync_line_edit_to_current()


def _content_decks(window, content: str) -> List[Tuple[int, List[int]]]:
    """(number, unit ids) of the in-game teams saved for one content tile; units no longer owned are left out."""
    acc = window.account
    if not acc:
        return []
    # deck_type in the export: 1 and 22 were matched against the game's Arena / Siege deck lists;
    # 2 is the other 3-unit guild list (WGB). The export has no WGB defenses.
    decks = {
        "arena_off": lambda: acc.attack_decks.get(1, []),
        "arena_def": lambda: [(1, acc.arena_def_team())],
        "server_def": lambda: [(1, acc.server_arena_defense_unit_list)],
        "siege_off": lambda: acc.attack_decks.get(22, []),
        "siege_def": lambda: enumerate(acc.siege_def_teams(), start=1),
        "wgb_off": lambda: acc.attack_decks.get(2, []),
    }[content]()
    owned = [(int(seq), [u for u in ids if u in acc.units_by_id]) for seq, ids in decks]
    return [(seq, ids) for seq, ids in owned if ids]


def init_deck_picker(window) -> QWidget:
    """Content tiles plus the saved in-game teams of the chosen one; a click loads a team into the slots."""
    c = theme.C
    box = QWidget()
    box.setStyleSheet(
        f"QLabel#offContentGroup {{ color: {c['text_dim']}; font-size: 10pt; font-weight: 700; }}"
        f"QFrame#offContentLine {{ background: {c['border']}; }}"
        f"QPushButton#offDeckTile {{ background: {c['bg_mid']}; border: 1px solid {c['border']};"
        f" border-radius: {dp(10)}px; padding: {dp(5)}px {dp(10)}px {dp(5)}px {dp(8)}px;"
        f" font-size: 10pt; font-weight: 700; color: {c['text_dim']}; min-height: 0px; }}"
        f"QPushButton#offDeckTile:hover {{ background: {c['bg_card']}; border-color: {c['accent']}; color: {c['text']}; }}"
    )
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(dp(10))
    groups = QHBoxLayout()
    groups.setSpacing(dp(18))
    lay.addLayout(groups)
    window.off_content_tiles = {}
    for group, tiles in _CONTENT_GROUPS:
        col = QVBoxLayout()
        col.setSpacing(dp(6))
        groups.addLayout(col, len(tiles))
        head = QHBoxLayout()
        head.setSpacing(dp(10))
        col.addLayout(head)
        lbl = QLabel(tr(group))
        lbl.setObjectName("offContentGroup")
        head.addWidget(lbl)
        line = QFrame()
        line.setObjectName("offContentLine")
        line.setFixedHeight(1)
        head.addWidget(line, 1)
        row = QHBoxLayout()
        row.setSpacing(dp(8))
        col.addLayout(row)
        for key, _pool, colour in tiles:
            tile = ContentTile(tr(f"off.content_{key}"), colour)
            tile.clicked.connect(lambda _on=False, k=key: _on_content_tile(window, k))
            row.addWidget(tile, 1)
            window.off_content_tiles[key] = tile
    window.off_decks_open = False
    window.off_deck_flow = chips.FlowLayout(spacing=dp(8))
    lay.addLayout(window.off_deck_flow)
    set_content(window, _DEFAULT_CONTENT)
    return box


def refresh_team(window) -> None:
    """Header of the team card: the leader skill that counts for the chosen content."""
    card = getattr(window, "off_team", None)
    if card is None:  # the content is chosen before the card exists
        return
    ids = card.unit_ids()
    leader, pct = window.off_optimizer_speed_lead_uid, window.off_optimizer_speed_lead_pct
    if leader not in ids:
        leader, pct = (ids[0] if ids else 0), 0
    lead = tr("builder.lead", stat=tr("card_stat.SPD"), n=pct) if pct else ctx.lead_pill_text(window, leader, window.off_pool_mode)
    card.refresh(lead, "")


def set_content(window, content: str) -> None:
    """Choose the content tile; it decides which equipment and leader skills count."""
    window.off_content = content if content in _POOL_BY_CONTENT else _DEFAULT_CONTENT
    window.off_pool_mode = _POOL_BY_CONTENT[window.off_content]
    for key, tile in window.off_content_tiles.items():
        tile.setChecked(key == window.off_content)
    filled = getattr(window, "_populated_unit_combo_ids", None) or set()
    for cmb in window.off_optimizer_combos:
        cmb.rune_mode = window.off_pool_mode
        if id(cmb) in filled:  # keeps the monster, refreshes the speed shown for it
            window._populate_combo_with_units(cmb)
    refresh_team(window)


def _on_content_tile(window, content: str) -> None:
    window.off_decks_open = content != window.off_content or not window.off_decks_open
    set_content(window, content)
    refresh_decks(window)


def refresh_decks(window) -> None:
    for key, tile in window.off_content_tiles.items():
        tile.set_count(len(_content_decks(window, key)))
    flow = window.off_deck_flow
    while flow.count():
        old = flow.takeAt(0).widget()
        old.hide()
        old.deleteLater()
    if not window.off_decks_open:
        return
    decks = _content_decks(window, window.off_content)
    if not decks:
        flow.addWidget(QLabel(tr("off.decks_empty")))
        return
    for seq, ids in decks:
        btn = QPushButton(str(seq))
        btn.setObjectName("offDeckTile")
        btn.setLayoutDirection(Qt.RightToLeft)  # deck number left of the portraits, as in game
        icon, size = _deck_icon(window, ids)
        btn.setIcon(icon)
        btn.setIconSize(size)
        names = ", ".join(_short_name(window, u) for u in ids)
        btn.setToolTip(names)
        btn.setAccessibleName(f"{seq}: {names}")
        btn.clicked.connect(lambda _c=False, s=seq, i=ids: _load_deck(window, s, i))
        flow.addWidget(btn)


def _deck_icon(window, ids: List[int]) -> Tuple[QIcon, QSize]:
    """Overlapping round portraits (avatar stack); the background-coloured ring separates them."""
    px, step = dp(38), dp(31)
    width = px + (len(ids) - 1) * step
    pix = QPixmap(width * 2, px * 2)
    pix.setDevicePixelRatio(2.0)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    for i, uid in enumerate(ids):
        rect = QRectF(i * step + 1.5, 1.5, px - 3, px - 3)
        path = QPainterPath()
        path.addEllipse(rect)
        p.setPen(QPen(QColor(theme.C["bg"]), 3))
        p.drawPath(path)
        p.save()
        p.setClipPath(path)
        window._unit_icon_for_unit_id(uid).paint(p, rect.toRect())
        p.restore()
        unit = window.account.units_by_id[uid]
        p.setPen(QPen(element_colour(window.monster_db.element_for(unit.unit_master_id)), 1.6))
        p.drawPath(path)
    p.end()
    return QIcon(pix), QSize(width, px)


def _load_deck(window, seq: int, ids: List[int]) -> None:
    set_units(window, ids)
    window.lbl_off_optimizer_validate.setText(
        tr("off.deck_loaded", n=seq, names=", ".join(_short_name(window, u) for u in ids)))
    window.off_decks_open = False  # fold the list away so the results get the room
    refresh_decks(window)


def on_edit_presets(window) -> None:
    if not window.account:
        return
    ids = _units_for_action(window)
    if not ids:
        return
    unit_rows = [(uid, window._unit_text(uid)) for uid in ids]
    speed_lead_pct_by_uid = _speed_lead_pct_by_uid(window, ids)
    effect_caps = ctx.effect_capabilities_by_unit(window, ids)
    order_turn_effects = [_turn_effects_with_defaults(window, ids)]
    team_size = _team_size(ids)
    dlg = BuildDialog(
        window,
        tr("off.builds_title"),
        unit_rows,
        window.presets,
        OFF_OPTIMIZER_MODE,
        window.account,
        window._unit_icon_for_unit_id,
        team_size=team_size,
        order_teams=[unit_rows],
        order_team_titles=[tr("off.title")],
        order_turn_effects=order_turn_effects,
        show_turn_effect_controls=True,
        order_turn_effect_capabilities=effect_caps,
        show_speed_lead_controls=True,
        order_speed_leaders=[int(getattr(window, "off_optimizer_speed_lead_uid", 0) or 0)],
        order_speed_lead_pct_by_unit=speed_lead_pct_by_uid,
        order_speed_lead_pct_by_team=[int(getattr(window, "off_optimizer_speed_lead_pct", 0) or 0)],
        skill_icon_path=lambda name: window.monster_db.asset_path(Path("skills") / name, window.assets_dir),
        current_rune_mode="arena" if window.off_pool_mode == "arena" else "siege",
    )
    if dlg.exec() != QDialog.Accepted:
        return
    window.presets.save(window.presets_path)
    orders = dlg.team_order_by_lists()
    if orders:
        order = [int(uid) for uid in list(orders[0] or []) if int(uid) > 0]
        for slot, uid in enumerate(order[:team_size]):
            cmb = window.off_optimizer_combos[slot]
            pos = cmb.findData(int(uid))
            if pos >= 0:
                cmb.setCurrentIndex(pos)
                if hasattr(cmb, "_sync_line_edit_to_current"):
                    cmb._sync_line_edit_to_current()
    lead_uids = dlg.team_speed_lead_by_lists()
    lead_pcts = dlg.team_speed_lead_pct_by_lists()
    window.off_optimizer_speed_lead_uid = int(lead_uids[0]) if lead_uids else 0
    window.off_optimizer_speed_lead_pct = int(lead_pcts[0]) if lead_pcts else 0
    effect_lists = dlg.team_turn_effects_by_lists()
    window.off_optimizer_turn_effects = dict(effect_lists[0]) if effect_lists else {}
    refresh_team(window)
    save_state(window)
    show_toast(window, tr("dlg.builds_saved_title"), "success")


def _opening_order_from_presets(window, ids: List[int]) -> List[int]:
    indexed: List[Tuple[int, int, int]] = []
    for pos, uid in enumerate(ids):
        builds = window.presets.get_unit_builds(OFF_OPTIMIZER_MODE, int(uid))
        b0 = builds[0] if builds else None
        turn = int(getattr(b0, "turn_order", 0) or 0) if b0 is not None else 0
        opt = int(getattr(b0, "optimize_order", 0) or 0) if b0 is not None else 0
        indexed.append((int(turn or opt or 0), int(pos), int(uid)))
    with_order = [row for row in indexed if row[0] > 0]
    without_order = [row for row in indexed if row[0] <= 0]
    with_order.sort(key=lambda row: (row[0], row[1]))
    without_order.sort(key=lambda row: row[1])
    return [uid for _, _, uid in (with_order + without_order)]


def on_optimize(window) -> None:
    if not window.account:
        return
    ids = _units_for_action(window)
    if not ids:
        return
    save_state(window)
    quality_profile = str(window.combo_quality_profile_off_optimizer.currentData() or "gpu_combo")
    workers = window._effective_workers(quality_profile, window.combo_workers_off_optimizer)
    strategy = str(window.combo_off_optimizer_strategy.currentData() or STRATEGY_FIRST_TURN)
    order = _opening_order_from_presets(window, ids)
    raw_effects = _turn_effects_with_defaults(window, ids)
    turn_effects: Dict[int, OpeningTurnEffect] = {}
    for uid in ids:
        cfg = dict(raw_effects.get(int(uid), {}) or {})
        atb = float(cfg.get("atb_boost_pct", 0.0) or 0.0)
        spd = bool(cfg.get("applies_spd_buff", False))
        include_caster = bool(cfg.get("include_caster", True))
        if atb > 0.0 or spd:
            turn_effects[int(uid)] = OpeningTurnEffect(
                atb_boost_pct=float(atb),
                applies_spd_buff=bool(spd),
                include_caster=bool(include_caster),
                single_target=bool(cfg.get("single_target", False)),
            )
    leader_bonus = _leader_bonus(window, ids)
    unit_archetype_by_uid = ctx.optimizer_archetype_by_uid(window, ids)
    unit_artifact_hints_by_uid = ctx.optimizer_artifact_hints_by_uid(window, ids)
    running_text = tr("result.opt_running", mode=tr("off.title"))
    res = window._run_with_busy_progress(
        running_text,
        lambda is_cancelled, register_solver, progress_cb: optimize_off_optimizer(
            window.account,
            window.presets,
            OffOptimizerRequest(
                unit_ids=ids,
                pool_mode=window.off_pool_mode,
                strategy=strategy,
                expected_opening_order=order,
                unit_turn_order={int(uid): idx + 1 for idx, uid in enumerate(order)},
                unit_spd_leader_bonus_flat=leader_bonus,
                turn_effects_by_unit=turn_effects,
                unit_archetype_by_uid=unit_archetype_by_uid,
                unit_artifact_hints_by_uid=unit_artifact_hints_by_uid,
                workers=workers,
                quality_profile=quality_profile,
                pass_count=3,
                is_cancelled=is_cancelled,
                register_solver=register_solver,
                progress_callback=progress_cb,
                broken_set_excluded_set_ids=set(window._broken_slot_excluded_set_ids() or set()),
            ),
        ),
    )
    opt = getattr(res, "optimization", None)
    results = list(getattr(opt, "results", None) or [])
    tune = getattr(res, "mirror_tune", None)
    summary, reached = _result_summary(window, ids, results, tune, strategy)
    lines = [summary]
    lines += [f"• {_short_name(window, int(r.unit_id))}: {r.message}" for r in results if not r.ok]
    window.off_optimizer_tune = tune
    refresh_opening_turns(window)
    if tune and tune.turns:
        lines.append(tr("off.opening_title"))
        lines.extend(_opening_turn_text(window, turn) for turn in tune.turns)
    if opt is not None and str(getattr(opt, "message", "") or ""):
        lines.append(tr("off.details", details=str(opt.message)))
    full_msg = "\n".join(lines)
    # Short line in the status bar; reasons, turn order and solver stats in the tooltip/dialog.
    window.lbl_off_optimizer_validate.setText(summary)
    window.lbl_off_optimizer_validate.setToolTip(full_msg)
    show_toast(window, summary, "success" if reached else "warning")
    preview = SavedOptimization(
        id="",
        name="",
        mode=OFF_OPTIMIZER_MODE,
        teams=[ids],
        results=[
            SavedUnitResult(
                unit_id=int(r.unit_id),
                runes_by_slot=dict(r.runes_by_slot),
                artifacts_by_type=dict(r.artifacts_by_type or {}),
                final_speed=int(r.final_speed or 0),
            )
            for r in results
            if r.ok and r.runes_by_slot
        ],
    )
    window.off_optimizer_result_cards.render_saved_optimization(
        preview,
        window.account,
        window.monster_db,
        window.assets_dir,
        rune_mode="arena" if window.off_pool_mode == "arena" else "siege",
    )
    if results:
        window._show_optimize_results(
            tr("off.title"),
            full_msg,
            results,
            unit_team_index={int(uid): 0 for uid in ids},
            unit_display_order={int(uid): idx for idx, uid in enumerate(ids)},
            mode=OFF_OPTIMIZER_MODE,
            teams=[ids],
            team_header_by_index={0: tr("off.title")},
            group_size=_team_size(ids),
        )
