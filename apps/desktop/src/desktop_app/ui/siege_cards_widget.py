from __future__ import annotations

import math
import weakref
from functools import lru_cache
from pathlib import Path
from typing import ClassVar, List, Dict, Optional, Tuple, Any

from PySide6.QtCore import QEvent, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QScrollArea, QPushButton, QGridLayout, QSizePolicy,
)

from desktop_app.domain.models import AccountData, Rune, Unit, Artifact, Relic, compute_unit_stats
from desktop_app.domain.monster_db import MonsterDB
from desktop_app.domain.optimization_store import SavedOptimization
from desktop_app.domain.presets import EFFECT_ID_TO_MAINSTAT_KEY, SET_NAMES
from desktop_app.domain.artifact_effects import (
    ARTIFACT_MAIN_FOCUS_BY_EFFECT_ID,
    artifact_effect_text,
    artifact_rank_label,
)
from desktop_app.domain.rune_quality import rune_quality_class
from desktop_app.engine.efficiency import rune_efficiency
from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp
from desktop_app.ui.relic_overview_widget import _main_property_text, _unique_property_text, relic_icon
from desktop_app.ui.widgets.unit_slot_card import _Portrait

from desktop_app.ui import theme as _theme


@lru_cache(maxsize=None)
def _rune_set_icon_cached(assets_dir: str, set_id: int) -> QIcon:
    # Cards render dozens of runes each; load every set icon from disk only once.
    name = SET_NAMES.get(set_id, "")
    slug = name.lower().replace(" ", "_") if name else str(set_id)
    icon_path = Path(assets_dir) / "runes" / "sets" / f"{set_id}_{slug}.png"
    return QIcon(str(icon_path)) if icon_path.exists() else QIcon()


def _element_colours() -> Dict[str, str]:
    c = _theme.C
    return {
        "Fire": c["elem_fire"], "Water": c["elem_water"],
        "Wind": c["elem_wind"], "Light": c["elem_light"],
        "Dark": c["elem_dark"],
    }


# Keep module-level dict for backward compat (refreshed on access via function)
_ELEMENT_COLOURS: Dict[str, str] = {
    "Fire": "#e74c3c", "Water": "#3498db", "Wind": "#f1c40f",
    "Light": "#ecf0f1", "Dark": "#8e44ad",
}
_RTA_GRID_MIN_COLUMNS = 4
_RTA_GRID_MAX_COLUMNS = 6

# ── rune quality border colours for slot buttons ─────────────
_RUNE_QUALITY_BORDER: Dict[int, str] = {
    1:  "#555555",  # Normal   – grey
    11: "#555555",
    2:  "#27ae60",  # Magic    – green
    12: "#27ae60",
    3:  "#3498db",  # Rare     – blue
    13: "#3498db",
    4:  "#9b59b6",  # Hero     – purple
    14: "#9b59b6",
    5:  "#e67e22",  # Legend   – orange
    6:  "#e67e22",
    15: "#e67e22",
    16: "#e67e22",
}



def _card_stat_label(key: str) -> str:
    return tr("card_stat." + key)


_PCT_KEYS = {"HP%", "ATK%", "DEF%", "CR", "CD", "RES", "ACC"}


# ── rich HTML tooltip for a rune ─────────────────────────────
_ASSETS = Path(__file__).resolve().parents[1] / "assets"


def _rune_stat_parts(eff_id: int, value: int) -> Tuple[str, str]:
    key = EFFECT_ID_TO_MAINSTAT_KEY.get(int(eff_id or 0), f"Eff {eff_id}")
    name = tr("card_stat." + key.rstrip("%"))
    return (name if not name.startswith("card_stat.") else key.rstrip("%")), f"+{value}{'%' if key in _PCT_KEYS else ''}"


def _rune_rich_tooltip(rune: Rune, footer: str = "") -> str:
    """Rune as a small card like in game: set icon + quality header, big main stat, subs table."""
    c = _theme.C
    dim = c["text_dim"]
    set_id = int(rune.set_id or 0)
    set_name = SET_NAMES.get(set_id, "?")
    cls = rune_quality_class(rune)
    quality = _RUNE_QUALITY_BORDER.get(cls, dim)
    tier = {2: "magic", 3: "rare", 4: "hero", 5: "legend", 6: "legend"}.get(cls % 10, "normal")
    tier_text = tr(f"overview.quality_{tier}") + (" · " + tr("tooltip.ancient") if cls > 10 else "")
    icon = _ASSETS / "runes" / "sets" / f"{set_id}_{set_name.lower().replace(' ', '_')}.png"
    img = f"<img src='{icon.as_posix()}' width='34' height='34'>" if icon.exists() else ""
    main_name, main_val = _rune_stat_parts(int(rune.pri_eff[0] or 0), int(rune.pri_eff[1] or 0))
    html = [
        "<table cellspacing='0' cellpadding='0'><tr>"
        f"<td valign='middle' style='padding-right:8px'>{img}</td>"
        f"<td valign='middle'><span style='font-size:12pt; font-weight:700'>{set_name}</span>"
        f"<span style='color:{dim}'>&nbsp; {tr('ui.slot')} {int(rune.slot_no or 0)}</span><br>"
        f"<span style='color:{quality}; font-weight:600'>{tier_text}</span></td>"
        f"<td valign='top' align='right' style='padding-left:18px; color:{quality}; font-size:12pt; font-weight:700'>"
        f"+{int(rune.upgrade_curr or 0)}</td></tr></table>",
        f"<p style='margin-top:6px; margin-bottom:2px; font-size:13pt; font-weight:700'>{main_name} {main_val}</p>",
    ]
    if rune.prefix_eff and int(rune.prefix_eff[0] or 0) != 0:
        name, val = _rune_stat_parts(int(rune.prefix_eff[0] or 0), int(rune.prefix_eff[1] or 0))
        html.append(f"<p style='margin:0; color:{dim}'>{name} {val}</p>")
    rows = []
    for sec in rune.sec_eff or []:
        if not sec:
            continue
        eff_id, val = int(sec[0] or 0), int(sec[1] or 0)
        gem = len(sec) >= 3 and int(sec[2] or 0)
        grind = int(sec[3] or 0) if len(sec) >= 4 else 0
        name, total = _rune_stat_parts(eff_id, val + grind)
        colour = "#1abc9c" if gem else c["text"]
        extra = f" <span style='color:#f39c12'>({val}+{grind})</span>" if grind else ""
        mark = " <span style='color:#1abc9c'>◆</span>" if gem else ""
        rows.append(
            f"<tr><td style='color:{colour}; padding-right:14px'>{name}{mark}</td>"
            f"<td align='right' style='color:{colour}; font-weight:600'>{total}</td><td>{extra}</td></tr>"
        )
    if rows:
        html.append(f"<table cellspacing='0' cellpadding='1' style='margin-top:6px'>{''.join(rows)}</table>")
    if footer:
        html.append(f"<p style='margin-top:6px'>{footer}</p>")
    return "".join(html)


def _artifact_kind_label(type_id: int) -> str:
    if type_id == 1:
        return tr("artifact.attribute")
    if type_id == 2:
        return tr("artifact.type")
    return str(type_id)


def _artifact_quality_tier(art: Artifact | None) -> str:
    if art is None:
        return "legend"
    base_rank = int(getattr(art, "original_rank", 0) or 0)
    if base_rank <= 0:
        base_rank = int(getattr(art, "rank", 0) or 0)
    if base_rank >= 5:
        return "legend"
    if base_rank >= 4:
        return "hero"
    return "rare"


def _artifact_center_slug(art: Artifact | None) -> str:
    if art is None:
        return ""
    t = int(getattr(art, "type_", 0) or 0)
    attr = int(getattr(art, "attribute", 0) or 0)
    # SW export values (checked against the wearers in a real export):
    # type 1 (attribute artifacts): same codes as monsters, 1..5 => water/fire/wind/light/dark
    # type 2 (type artifacts):      unit_style 1..4 => attack/defense/hp/support (some exports 6..9)
    # 98 marks artifacts usable on any element/archetype.
    if t == 1:
        return {
            1: "water",
            2: "fire",
            3: "wind",
            4: "light",
            5: "dark",
        }.get(attr, "")
    if t == 2:
        return {
            6: "attack",
            7: "defense",
            8: "hp",
            9: "support",
            1: "attack",
            2: "defense",
            3: "hp",
            4: "support",
        }.get(attr, "")
    return ""


def _artifact_type_icon(type_id: int, quality_tier: str = "legend", art: Artifact | None = None) -> QIcon:
    tier = str(quality_tier or "legend").strip().lower()
    if tier not in ("rare", "hero", "legend"):
        tier = "legend"
    return _artifact_pixmap_icon(int(type_id or 0), tier, _artifact_center_slug(art))


@lru_cache(maxsize=64)
def _artifact_pixmap_icon(t: int, tier: str, center_slug: str) -> QIcon:
    """In-game artifact icon (as on swcalc.cz): quality frame with the element/archetype symbol on its gem."""
    assets_ui = Path(__file__).resolve().parents[1] / "assets" / "ui"
    kind = {1: "attribute", 2: "archetype"}.get(t, "")
    frame = QPixmap(str(assets_ui / f"artifact_frame_{kind}_{tier}.png")) if kind else QPixmap()
    if frame.isNull():
        return QIcon()
    side = 106  # swcalc lays both layers out on a 106 px square
    canvas = QPixmap(side, side)
    canvas.fill(Qt.transparent)
    painter = QPainter(canvas)
    painter.drawPixmap((side - frame.width()) // 2, (side - frame.height()) // 2, frame)
    symbol = QPixmap(str(assets_ui / f"artifact_symbol_{center_slug}_{tier}.png")) if center_slug else QPixmap()
    if not symbol.isNull():  # "any element/archetype" artifacts (98) keep the bare gem
        painter.drawPixmap((side - symbol.width()) // 2, (side - symbol.height()) // 2, symbol)
    painter.end()
    return QIcon(canvas)


def _artifact_focus(art: Artifact) -> str:
    if not art.pri_effect:
        return ""
    try:
        return str(ARTIFACT_MAIN_FOCUS_BY_EFFECT_ID.get(int(art.pri_effect[0] or 0), ""))
    except Exception:
        return ""


def _artifact_effect_text(effect_id: int, value: int | float | str) -> str:
    return artifact_effect_text(effect_id, value, fallback_prefix="Eff")


def _artifact_rich_tooltip(art: Artifact) -> str:
    kind = _artifact_kind_label(int(art.type_ or 0))
    focus = _artifact_focus(art) or "—"
    base_rank = int(getattr(art, "original_rank", 0) or 0)
    if base_rank <= 0:
        base_rank = int(art.rank or 0)
    quality = artifact_rank_label(base_rank, fallback_prefix="Rank")
    lines = [
        f"<b>{kind} {tr('ui.artifact')}</b> &nbsp; ID {int(art.artifact_id or 0)}",
        f"{tr('card.focus')} <b>{focus}</b> &nbsp; {tr('overview.quality')} {quality} &nbsp; +{int(art.level or 0)}",
    ]
    if art.sec_effects:
        lines.append(f"<b>{tr('ui.subs')}:</b>")
        for sec in art.sec_effects:
            if not sec:
                continue
            try:
                eff_id = int(sec[0] or 0)
            except Exception:
                continue
            val = sec[1] if len(sec) > 1 else 0
            rolls = int(sec[2] or 0) if len(sec) > 2 else 0
            lines.append(f"&nbsp;&bull;&nbsp;{_artifact_effect_text(eff_id, val)} [{tr('ui.rolls', n=rolls)}]")
    return "<br>".join(lines)


def _unit_base_stats(unit: Unit) -> Dict[str, int]:
    return {
        "HP": int((unit.base_con or 0) * 15),
        "ATK": int(unit.base_atk or 0),
        "DEF": int(unit.base_def or 0),
        "SPD": int(unit.base_spd or 0),
        "CR": int(unit.crit_rate or 15),
        "CD": int(unit.crit_dmg or 50),
        "RES": int(unit.base_res or 15),
        "ACC": int(unit.base_acc or 0),
    }


def _leader_bonus_for_unit(unit: Unit, leader_skill: Any) -> Dict[str, int]:
    out: Dict[str, int] = {}
    if leader_skill is None:
        return out
    stat = str(getattr(leader_skill, "stat", "") or "").upper()
    amount = int(getattr(leader_skill, "amount", 0) or 0)
    if amount <= 0:
        return out
    base = _unit_base_stats(unit)
    if stat == "HP%":
        out["HP"] = int(base["HP"] * amount / 100)
    elif stat == "ATK%":
        out["ATK"] = int(base["ATK"] * amount / 100)
    elif stat == "DEF%":
        out["DEF"] = int(base["DEF"] * amount / 100)
    elif stat == "SPD%":
        out["SPD"] = int(base["SPD"] * amount / 100)
    elif stat == "CR%":
        out["CR"] = int(amount)
    elif stat == "CD%":
        out["CD"] = int(amount)
    elif stat == "RES%":
        out["RES"] = int(amount)
    elif stat == "ACC%":
        out["ACC"] = int(amount)
    return out


def _artifact_stat_bonus(artifacts: List[Artifact]) -> Dict[str, int]:
    out: Dict[str, int] = {k: 0 for k in ("HP", "ATK", "DEF", "SPD", "CR", "CD", "RES", "ACC")}

    def _acc(eff_id: int, value: int) -> None:
        # Keep only direct primary-stat effects; artifact combat effects are not base stat lines.
        if eff_id in (1, 100):
            out["HP"] += int(value)
        elif eff_id in (3, 101):
            out["ATK"] += int(value)
        elif eff_id in (5, 102):
            out["DEF"] += int(value)

    for art in artifacts or []:
        try:
            if art.pri_effect and len(art.pri_effect) >= 2:
                _acc(int(art.pri_effect[0] or 0), int(art.pri_effect[1] or 0))
        except Exception:
            pass
    return out


def _build_stat_breakdown(
    unit: Unit,
    artifacts: List[Artifact],
    total_with_tower_and_leader: Dict[str, int],
    leader_bonus: Dict[str, int],
    sky_tribe_totem_spd_pct: int = 0,
) -> Dict[str, Dict[str, int]]:
    base = _unit_base_stats(unit)
    totem_spd = int(base["SPD"] * int(sky_tribe_totem_spd_pct or 0) / 100)
    total = {k: int(total_with_tower_and_leader.get(k, 0)) for k in base.keys()}
    # subtract totem bonus from SPD so card shows only rune values
    total["SPD"] -= totem_spd
    leader = {k: int(leader_bonus.get(k, 0)) for k in base.keys()}
    total_no_leader = {k: int(total[k] - leader[k]) for k in base.keys()}
    art = _artifact_stat_bonus(artifacts)
    total_no_leader = {k: int(total_no_leader[k] + art.get(k, 0)) for k in base.keys()}
    total_with_leader = {k: int(total_no_leader[k] + leader[k]) for k in base.keys()}
    rune_art: Dict[str, int] = {}
    for k in base.keys():
        rune_art[k] = int(total_no_leader[k] - base[k])
    return {
        k: {
            "base": int(base[k]),
            "rune_art": int(rune_art[k]),
            "total": int(total_no_leader[k]),
            "total_leader": int(total_with_leader[k]),
            # what the game sees at battle start (tower included), e.g. for relic thresholds
            "battle": int(total_with_leader[k] + (totem_spd if k == "SPD" else 0)),
        }
        for k in base.keys()
    }


# ============================================================
#  MonsterCard – one monster: header, stats | effects | equipment
# ============================================================
_TILE = 46  # dp, equipment tile edge


def _set_chip(icon: QIcon, text: str) -> QFrame:
    chip = QFrame()
    chip.setObjectName("setChip")
    chip.setToolTip(text)
    row = QHBoxLayout(chip)
    row.setContentsMargins(dp(6), dp(2), dp(8), dp(2))
    row.setSpacing(dp(4))
    if not icon.isNull():
        ic = QLabel()
        ic.setPixmap(icon.pixmap(dp(18), dp(18)))
        row.addWidget(ic)
    chip.text_label = QLabel(text)  # hidden on narrow cards, the tooltip keeps the name
    row.addWidget(chip.text_label)
    return chip


def _tile(pixmap_icon: QIcon, tooltip: str, border: str, fill: str = "transparent", icon_px: int = 38) -> QLabel:
    tile = QLabel()
    tile.setFixedSize(dp(_TILE), dp(_TILE))
    tile.setAlignment(Qt.AlignCenter)
    if not pixmap_icon.isNull():
        tile.setPixmap(pixmap_icon.pixmap(dp(icon_px), dp(icon_px)))
    tile.setToolTip(tooltip)
    tile.setStyleSheet(
        f"QLabel {{ background: {fill}; border: 1px {'solid' if pixmap_icon and not pixmap_icon.isNull() else 'dashed'} {border};"
        f" border-radius: {dp(8)}px; }}"
    )
    return tile


def _alpha(hex_colour: str, alpha: float) -> str:
    c = hex_colour.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def _relic_name(relic: Relic) -> str:
    """Like the game's title: level + relic type, e.g. "+12 Valiant-Relikt"."""
    group = tr(f"relic_opt.group.{relic.group}") if relic.group else tr("card.relic")
    return tr("card.relic_name", level=int(relic.level or 0), group=group)


def _relic_tier_colour(relic: Relic) -> str:
    """Rune quality colours (green/blue/purple/orange); normal stays dim so it remains readable."""
    tier_class = {"magic": 2, "rare": 3, "hero": 4, "legend": 5}.get(relic.tier)
    return _RUNE_QUALITY_BORDER[tier_class] if tier_class else _theme.C["text_dim"]


def _relic_tooltip(relic: Relic, stats: Dict[str, int]) -> str:
    return (
        f"<b>{_relic_name(relic)}</b> &nbsp; {_main_property_text(relic)}<br>"
        f"{_unique_property_text(relic)}<br>"
        f"<span style='color:{_theme.C['text_dim']}'>"
        f"{tr('card.relic_battle_start', pct=relic.unique_bonus_pct(stats))}<br>"
        f"{tr('card.relic_level', tier=relic.tier.capitalize(), cur=int(relic.durability or 0))}</span>"
    )


def _skill_tile(icon: QIcon, name: str, level: int, max_level: int) -> QLabel:
    """Skill icon with its level in the corner, green once maxed (as in the game's deck view)."""
    side = dp(26)
    pix = QPixmap(side * 2, side * 2)
    pix.setDevicePixelRatio(2.0)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    path = QPainterPath()
    path.addRoundedRect(QRectF(0, 0, side, side), dp(6), dp(6))
    p.fillPath(path, QColor(_theme.C["bg_input"]))
    if not icon.isNull():
        p.setClipPath(path)
        icon.paint(p, QRect(0, 0, side, side))
        p.setClipping(False)
    maxed = max_level > 1 and level >= max_level
    font = QFont()
    font.setPixelSize(dp(9))
    font.setBold(True)
    p.setFont(font)
    text = str(level)
    w = p.fontMetrics().horizontalAdvance(text) + dp(5)
    badge = QRectF(side - w, side - dp(11), w, dp(11))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 200))
    p.drawRoundedRect(badge, dp(3), dp(3))
    p.setPen(QColor(_theme.C["green"] if maxed else "#ffffff"))
    p.drawText(badge, Qt.AlignCenter, text)
    p.end()
    lbl = QLabel()
    lbl.setPixmap(pix)
    lbl.setToolTip(f"{name} · Lv {level}/{max_level}" if max_level > 1 else name)
    return lbl


def _skills_for(account: AccountData, monster_db: MonsterDB, assets_dir: Path, unit: Unit) -> List[Tuple[QIcon, str, int, int]]:
    icons = {**monster_db.skill_icons, **account.skill_icons}
    max_levels = {**monster_db.skill_max_levels, **account.skill_max_levels}
    out = []
    for skill_id, level in unit.skills or ():
        file = str(icons.get(skill_id, "") or "").strip().removesuffix(".png")
        path = monster_db.asset_path(Path("skills") / f"{file}.png", assets_dir) if file else None
        out.append((QIcon(str(path)) if path else QIcon(), str(monster_db.skill_names.get(skill_id, "") or ""),
                    int(level), int(max_levels.get(skill_id, 0) or 0)))
    return out


class MonsterCard(QFrame):
    # 0 = Gesamt, 1 = Gesamt+LS, 2 = Detail (Base + Bonus)
    _view_mode: ClassVar[int] = 2
    _all_instances: ClassVar[weakref.WeakSet["MonsterCard"]] = weakref.WeakSet()
    _WIDE_MIN = 620  # dp; narrower cards move the effects column below the stats

    def __init__(
        self,
        unit: Unit,
        name: str,
        element: str,
        monster_icon: QIcon,
        equipped_runes: List[Rune],
        computed_stats: Dict[str, Dict[str, int]],
        assets_dir: Path,
        equipped_artifacts: Optional[List[Artifact]] = None,
        relic: Optional[Relic] = None,
        parent: QWidget | None = None,
        skills: Optional[List[Tuple[QIcon, str, int, int]]] = None,
        leader: bool = False,
        *,
        allow_wide_layout: bool = True,
    ):
        super().__init__(parent)
        MonsterCard._all_instances.add(self)
        self._skills = list(skills or [])
        self._leader = bool(leader)
        self.setProperty("hoverCard", True)
        self._runes = equipped_runes
        self._artifacts = list(equipped_artifacts or [])
        self._assets_dir = assets_dir
        self._computed_stats = computed_stats
        self._relic = relic
        self._allow_wide_layout = allow_wide_layout
        self._wide: Optional[bool] = None

        c = _theme.C
        accent = _element_colours().get(element, c["border"])
        self.setStyleSheet(f"""
            MonsterCard {{
                background: {c['card_bg']};
                border: 1px solid {c['card_border']};
                border-top: 2px solid {accent};
                border-radius: {dp(8)}px;
            }}
            QLabel {{ color: {c['text']}; font-size: 11pt; background: transparent; border: none; }}
            QFrame#setChip {{ background: {c['bg_mid']}; border: 1px solid {c['border']}; border-radius: {dp(6)}px; }}
            QFrame#setChip QLabel {{ font-weight: 600; }}
            QFrame#cardRule {{ background: {c['border']}; border: none; }}
            QPushButton#statsMode {{
                background: {c['bg_mid']}; color: {c['text_dim']};
                border: 1px solid {c['border']}; border-radius: {dp(10)}px;
                padding: {dp(2)}px {dp(10)}px; min-height: 0px; font-size: 10pt;
            }}
            QPushButton#statsMode:hover {{ color: {c['text']}; border-color: {c['border_hover']}; }}
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        root = QVBoxLayout(self)
        root.setContentsMargins(dp(12), dp(10), dp(12), dp(12))
        root.setSpacing(dp(8))

        rune_by_slot = {int(r.slot_no or 0): r for r in equipped_runes}
        root.addLayout(self._build_header(name, monster_icon, equipped_runes))
        sub_row = QHBoxLayout()
        sub = QLabel(self._sub_line_text(unit, rune_by_slot))
        sub.setStyleSheet(f"color: {c['text_dim']}; font-size: 10.5pt;")
        sub_row.addWidget(sub, 1)
        self._stats_mode_button = QPushButton()
        self._stats_mode_button.setObjectName("statsMode")
        self._stats_mode_button.setCursor(Qt.PointingHandCursor)
        self._stats_mode_button.setToolTip(tr("card.stats_switch"))
        self._stats_mode_button.clicked.connect(self._cycle_stats)
        sub_row.addWidget(self._stats_mode_button)
        root.addLayout(sub_row)
        rule = QFrame()
        rule.setObjectName("cardRule")
        rule.setFixedHeight(1)
        root.addWidget(rule)

        self._stats_grid = QGridLayout()
        self._stats_grid.setHorizontalSpacing(dp(10))
        self._stats_grid.setVerticalSpacing(dp(2))
        self._stats_grid.setContentsMargins(0, 0, 0, 0)
        self._stats_grid.setColumnMinimumWidth(0, dp(78))
        self._stats_grid.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self._stats_box = QWidget()
        self._stats_box.setLayout(self._stats_grid)
        self._refresh_stats()

        self._effects_box = self._build_effects()
        self._items_box = self._build_items(rune_by_slot, monster_icon, accent)

        self._body = QGridLayout()
        self._body.setContentsMargins(0, 0, 0, 0)
        self._body.setHorizontalSpacing(dp(16))
        self._body.setVerticalSpacing(dp(10))
        root.addLayout(self._body)
        self._apply_body_layout(allow_wide_layout)

    # ── sections ─────────────────────────────────────────────
    def _build_header(self, name: str, monster_icon: QIcon, equipped_runes: List[Rune]) -> QHBoxLayout:
        top = QHBoxLayout()
        top.setSpacing(dp(8))
        name_lbl = QLabel(name)
        name_lbl.setTextFormat(Qt.PlainText)
        name_lbl.setStyleSheet("font-size: 13pt; font-weight: 700;")
        top.addWidget(name_lbl)
        if self._leader:
            lead = QLabel("LEADER")
            lead.setToolTip(tr("card.leader"))
            lead.setStyleSheet(
                f"background: #e8b33a; color: #1a1408; border-radius: {dp(4)}px;"
                f" padding: 0px {dp(5)}px; font-size: 8.5pt; font-weight: 800;"
            )
            top.addWidget(lead, 0, Qt.AlignVCenter)

        set_counts: Dict[int, int] = {}
        for r in equipped_runes:
            set_counts[int(r.set_id or 0)] = set_counts.get(int(r.set_id or 0), 0) + 1
        ordered = sorted(set_counts.items(), key=lambda item: (-item[1], str(SET_NAMES.get(item[0], ""))))
        self._set_chips: List[QFrame] = []
        first = True
        for sid, _cnt in ordered:
            set_name = SET_NAMES.get(sid, "")
            if not set_name:
                continue
            if not first:
                slash = QLabel("/")
                slash.setStyleSheet(f"color: {_theme.C['text_dim']};")
                top.addWidget(slash)
            chip = _set_chip(self._rune_set_icon(sid), set_name)
            self._set_chips.append(chip)
            top.addWidget(chip)
            first = False
        top.addStretch(1)
        for icon, skill_name, level, max_level in self._skills:
            top.addWidget(_skill_tile(icon, skill_name, level, max_level), 0, Qt.AlignVCenter)
        return top

    def _sub_line_text(self, unit: Unit, rune_by_slot: Dict[int, Rune]) -> str:
        mains = []
        for slot in (2, 4, 6):
            rune = rune_by_slot.get(slot)
            if rune:
                mains.append(f"{slot}·{EFFECT_ID_TO_MAINSTAT_KEY.get(int(rune.pri_eff[0] or 0), '–')}")
        if not self._runes:
            return f"Lv {int(unit.unit_level or 0)}"
        eff = f"{sum(rune_efficiency(r) for r in self._runes) / len(self._runes):.1f}%"
        return tr("card.sub_line", level=int(unit.unit_level or 0), mains="  ".join(mains) or "–", eff=eff)

    def _build_effects(self) -> QWidget:
        box = QWidget()
        col = QVBoxLayout(box)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(dp(3))
        dim = _theme.C["text_dim"]
        if self._relic is not None:
            stats = self._battle_stats()
            relic_lbl = QLabel(
                f"<span style='color:{_relic_tier_colour(self._relic)}; font-weight:700'>{_relic_name(self._relic)}</span>"
                f"&nbsp;&nbsp;<span style='color:{_theme.C['stat_key_color']}; font-weight:600'>"
                f"{_main_property_text(self._relic)}</span><br>"
                f"{_unique_property_text(self._relic)}"
                f" <span style='color:{_theme.C['stat_bonus_color']}'>(+{self._relic.unique_bonus_pct(stats)}%)</span>"
            )
            relic_lbl.setTextFormat(Qt.RichText)
            relic_lbl.setWordWrap(True)
            relic_lbl.setToolTip(_relic_tooltip(self._relic, stats))
            col.addWidget(relic_lbl)
            col.addSpacing(dp(4))
        else:
            none_lbl = QLabel(tr("card.no_relic"))
            none_lbl.setStyleSheet(f"color: {dim};")
            col.addWidget(none_lbl)

        totals: Dict[int, float] = {}
        for art in self._artifacts:
            for sec in art.sec_effects or []:
                try:
                    eff_id = int(sec[0] or 0)
                    totals[eff_id] = totals.get(eff_id, 0.0) + float(sec[1] if len(sec) > 1 else 0)
                except (TypeError, ValueError, IndexError):
                    continue
        for eff_id, value in totals.items():
            line = QLabel(_artifact_effect_text(eff_id, value))
            line.setWordWrap(True)
            col.addWidget(line)
        col.addStretch(1)
        return box

    def _build_items(self, rune_by_slot: Dict[int, Rune], monster_icon: QIcon, accent: str) -> QWidget:
        box = QWidget()
        self._items_grid = QGridLayout(box)
        self._items_grid.setContentsMargins(0, 0, 0, 0)
        self._items_grid.setSpacing(dp(6))
        border = _theme.C["border"]
        art_by_type: Dict[int, Artifact] = {int(a.type_ or 0): a for a in self._artifacts}
        self._art_tiles = []
        for art_type in (1, 2):
            art = art_by_type.get(art_type)
            icon = _artifact_type_icon(int(art_type), _artifact_quality_tier(art), art=art) if art else QIcon()
            self._art_tiles.append(_tile(icon, _artifact_rich_tooltip(art) if art else tr("artifact.no_artifact"), border, icon_px=42))
        if self._relic is not None:
            self._relic_tile = _tile(relic_icon(self._relic), _relic_tooltip(self._relic, self._battle_stats()), border, icon_px=40)
        else:
            self._relic_tile = _tile(QIcon(), tr("card.no_relic"), border)
        self._hex = self._rune_hex(rune_by_slot, monster_icon, accent)
        return box

    def _rune_hex(self, rune_by_slot: Dict[int, Rune], monster_icon: QIcon, accent: str) -> QWidget:
        """Runes around the portrait like in game: slot 1 on top, then clockwise."""
        t = dp(_TILE)
        r = (t + dp(5)) / math.cos(math.radians(30))  # neighbours sit r*cos30 apart sideways: keep a 5px gap
        box = QWidget()
        box.setFixedSize(int(r * math.sqrt(3) + t) + 2, int(2 * r + t) + 2)
        cx, cy = box.width() / 2, box.height() / 2
        border = _theme.C["border"]
        for slot in range(1, 7):
            rune = rune_by_slot.get(slot)
            if rune is None:
                tile = _tile(QIcon(), tr("artifact.no_rune"), border)
            else:
                quality = _RUNE_QUALITY_BORDER.get(rune_quality_class(rune), "#4a4a4a")
                tile = _tile(self._rune_set_icon(int(rune.set_id or 0)), _rune_rich_tooltip(rune), quality,
                             _alpha(quality, 0.18), icon_px=30)
            angle = math.radians(-90 + 60 * (slot - 1))
            tile.setParent(box)
            tile.move(int(cx + r * math.cos(angle) - t / 2), int(cy + r * math.sin(angle) - t / 2))
        portrait = _Portrait(box)
        portrait.setCursor(Qt.ArrowCursor)
        side = dp(50)
        portrait.setGeometry(int(cx - side / 2), int(cy - side / 2), side, side)
        portrait.set_unit(monster_icon, QColor(accent))
        return box

    def _place_items(self, wide: bool) -> None:
        g = self._items_grid
        for w in (*self._art_tiles, self._relic_tile, self._hex):
            g.removeWidget(w)
        if wide:  # as in game: artifacts left, relic right of the rune hexagon
            g.addWidget(self._art_tiles[0], 0, 0, Qt.AlignBottom)
            g.addWidget(self._art_tiles[1], 1, 0, Qt.AlignTop)
            g.addWidget(self._hex, 0, 1, 2, 1)
            g.addWidget(self._relic_tile, 0, 2, 2, 1, Qt.AlignVCenter)
        else:  # narrow cards: the item row moves under the hexagon
            g.addWidget(self._hex, 0, 0, 1, 3, Qt.AlignHCenter)
            for col, w in enumerate((*self._art_tiles, self._relic_tile)):
                g.addWidget(w, 1, col, Qt.AlignHCenter)

    def _battle_stats(self) -> Dict[str, int]:
        return {k: int(v.get("battle", v.get("total_leader", 0))) for k, v in self._computed_stats.items()}

    def _apply_body_layout(self, wide: bool) -> None:
        if wide == self._wide:
            return
        self._wide = wide
        for w in (self._stats_box, self._effects_box, self._items_box):
            self._body.removeWidget(w)
        if wide:
            self._body.addWidget(self._stats_box, 0, 0, Qt.AlignTop)
            self._body.addWidget(self._effects_box, 0, 1)
            self._body.addWidget(self._items_box, 0, 2, Qt.AlignTop)
            stretches = (0, 1, 0)
        else:
            self._body.addWidget(self._stats_box, 0, 0, Qt.AlignTop)
            self._body.addWidget(self._items_box, 0, 1, Qt.AlignTop | Qt.AlignRight)
            self._body.addWidget(self._effects_box, 1, 0, 1, 2)
            stretches = (1, 0, 0)
        for col, stretch in enumerate(stretches):
            self._body.setColumnStretch(col, stretch)
        for chip in self._set_chips:
            chip.text_label.setVisible(wide)
        self._place_items(wide)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._apply_body_layout(self._allow_wide_layout and self.width() >= dp(self._WIDE_MIN))

    def _refresh_stats(self) -> None:
        """Rebuild stats grid based on current view mode."""
        while self._stats_grid.count():
            item = self._stats_grid.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        cs = self._computed_stats
        mode = MonsterCard._view_mode
        self._stats_mode_button.setText(tr(("header.total", "card.stats_with_lead", "card.stats_breakdown")[mode]))
        _PERCENT_STATS = {"CR", "CD", "RES", "ACC"}
        # "in battle" adds the relic's unique effect, which the game only applies at battle start
        relic_bonus = (
            self._relic.unique_stat_bonus({k: int(v.get("base", 0)) for k, v in cs.items()}, self._battle_stats())
            if self._relic is not None and mode == 1 else {}
        )
        c = _theme.C
        _mf = f"font-family: {c['mono_font']};" if c["mono_font"] else ""
        row = 0

        def _value(text: str, colour: str, col: int) -> None:
            lbl = QLabel(text)
            lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            lbl.setStyleSheet(f"color: {colour}; {_mf}")
            self._stats_grid.addWidget(lbl, row, col)

        if mode == 2:
            for col, key in ((1, "header.base"), (2, "card.bonus")):
                hdr = QLabel(tr(key))
                hdr.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                hdr.setStyleSheet(f"font-size: 10pt; color: {c['text_dim']};")
                self._stats_grid.addWidget(hdr, row, col)
            row += 1

        for group in (["HP", "ATK", "DEF", "SPD"], ["CR", "CD", "RES", "ACC"]):
            for label in group:
                key_lbl = QLabel(_card_stat_label(label))
                key_lbl.setStyleSheet(f"color: {c['stat_key_color']}; font-weight: 600;")
                self._stats_grid.addWidget(key_lbl, row, 0)
                vals = cs.get(label, {})
                suffix = "%" if label in _PERCENT_STATS else ""

                def fmt(v: int, sign: str = "") -> str:
                    return f"{sign}{v:,}{suffix}".replace(",", ".")

                if mode == 0:
                    _value(fmt(int(vals.get("total", 0))), c["stat_val_color"], 1)
                elif mode == 1:
                    battle = int(vals.get("battle", vals.get("total_leader", vals.get("total", 0))))
                    _value(fmt(battle + relic_bonus.get(label, 0)), c["stat_ls_color"], 1)
                else:
                    _value(fmt(int(vals.get("base", 0))), c["stat_val_color"], 1)
                    _value(fmt(int(vals.get("rune_art", 0)), "+"), c["stat_bonus_color"], 2)
                row += 1
            if group[0] == "HP":
                self._stats_grid.setRowMinimumHeight(row, dp(6))
                row += 1

    def _cycle_stats(self) -> None:
        MonsterCard._view_mode = (MonsterCard._view_mode + 1) % 3
        for card in MonsterCard._all_instances:
            card._refresh_stats()

    # ── helpers ──────────────────────────────────────────────
    def _rune_set_icon(self, set_id: int) -> QIcon:
        return _rune_set_icon_cached(str(self._assets_dir), int(set_id))


# ============================================================
#  TeamCard – one defence (3 monsters)
# ============================================================
class TeamCard(QFrame):
    def __init__(
        self,
        team_index: int,
        units: List[Tuple[Unit, str, str, QIcon, List[Rune], List[Artifact], Dict[str, Dict[str, int]], Optional[Relic]]],
        assets_dir: Path,
        parent: QWidget | None = None,
        title: str | None = None,
        leader_uid: int = 0,
        skills_by_uid: Optional[Dict[int, List[Tuple[QIcon, str, int, int]]]] = None,
    ):
        super().__init__(parent)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, dp(6), 0, dp(6))
        column.setSpacing(dp(7))
        title_label = QLabel(title or tr("card.defense", n=team_index))
        title_label.setTextFormat(Qt.PlainText)
        title_label.setStyleSheet(f"font-size: 15pt; font-weight: 700;")
        column.addWidget(title_label)
        row = QHBoxLayout()
        row.setSpacing(dp(8))
        column.addLayout(row)
        for unit, name, element, icon, runes, artifacts, stats, relic in units:
            card = MonsterCard(
                unit,
                name,
                element,
                icon,
                runes,
                stats,
                assets_dir,
                equipped_artifacts=artifacts,
                relic=relic,
                skills=(skills_by_uid or {}).get(int(unit.unit_id)),
                leader=bool(leader_uid) and int(unit.unit_id) == int(leader_uid),
            )
            row.addWidget(card, 1)


# ============================================================
#  SiegeDefCardsWidget – top-level scrollable container
# ============================================================
class SiegeDefCardsWidget(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # ── speed-lead button bar (hidden by default, shown for RTA) ──
        self._lead_bar = QHBoxLayout()
        self._lead_bar.setSpacing(dp(4))
        self._lead_label = QLabel(tr("rta.spd_lead"))
        self._lead_label.setTextFormat(Qt.RichText)
        self._lead_bar.addWidget(self._lead_label)
        self._lead_bar.addStretch()
        self._lead_bar_widget = QWidget()
        self._lead_bar_widget.setLayout(self._lead_bar)
        self._lead_bar_widget.setVisible(False)
        outer.addWidget(self._lead_bar_widget)
        self._lead_buttons: List[QPushButton] = []
        self._current_speed_lead_pct = 0

        # ── state for RTA flat-grid re-rendering ──
        self._rta_grid_params: Optional[Dict] = None
        self._rta_grid_columns = _RTA_GRID_MIN_COLUMNS
        self._rta_flat_grid_active = False

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll.viewport().installEventFilter(self)
        outer.addWidget(self._scroll)

        self._container = QWidget()
        self._layout = QVBoxLayout(self._container)
        self._layout.setAlignment(Qt.AlignTop)
        self._layout.setContentsMargins(dp(4), dp(4), dp(4), dp(4))
        self._layout.setSpacing(dp(8))
        self._scroll.setWidget(self._container)

    def show_empty(self, text: str) -> None:
        self._clear()
        label = QLabel(text)
        label.setContentsMargins(dp(10), dp(12), dp(10), 0)
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {_theme.C['text_dim']};")
        self._layout.addWidget(label)

    def eventFilter(self, watched, event) -> bool:
        if watched is self._scroll.viewport() and event.type() == QEvent.Wheel:
            if self._rta_flat_grid_active and bool(event.modifiers() & Qt.ControlModifier):
                delta_y = int(event.angleDelta().y())
                if delta_y > 0:
                    self._set_rta_grid_columns(self._rta_grid_columns + 1)
                elif delta_y < 0:
                    self._set_rta_grid_columns(self._rta_grid_columns - 1)
                event.accept()
                return True
        return super().eventFilter(watched, event)

    # ── public API ───────────────────────────────────────────
    def _clear(self):
        while self._layout.count():
            item = self._layout.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.deleteLater()
        self._lead_bar_widget.setVisible(False)
        for btn in self._lead_buttons:
            self._lead_bar.removeWidget(btn)
            btn.deleteLater()
        self._lead_buttons.clear()
        self._rta_grid_params = None
        self._rta_flat_grid_active = False
        self._current_speed_lead_pct = 0

    def render(self, account: AccountData, monster_db: MonsterDB, assets_dir: Path,
               rune_mode: str = "siege"):
        """Render siege defense teams from imported account data."""
        self._clear()
        if not account:
            self.show_empty(tr("card.import_account"))
            return
        teams = account.siege_def_teams()
        if not teams:
            self.show_empty(tr("card.no_current_team"))
            return
        self._render_teams(teams, account, monster_db, assets_dir, rune_mode)

    def render_from_selections(self, teams: List[List[int]],
                               account: AccountData, monster_db: MonsterDB,
                               assets_dir: Path, rune_mode: str = "siege",
                               rune_overrides: Optional[Dict[int, List[Rune]]] = None,
                               artifact_overrides: Optional[Dict[int, List[Artifact]]] = None,
                               team_label_prefix: str = "",
                               team_titles: Optional[List[str]] = None):
        """Render manually selected teams (e.g. WGB builder).

        *teams* is a list of unit-id lists, e.g. [[uid1, uid2, uid3], ...].
        """
        self._clear()
        if not account or not teams:
            return
        self._render_teams(teams, account, monster_db, assets_dir, rune_mode,
                           rune_overrides, artifact_overrides, team_label_prefix,
                           team_titles=team_titles)

    def render_saved_optimization(self, opt: SavedOptimization,
                                  account: AccountData, monster_db: MonsterDB,
                                  assets_dir: Path, rune_mode: str = "siege"):
        """Render a saved optimization using its stored rune assignments."""
        self._clear()
        runes_by_id = account.runes_by_id()
        artifacts_by_id = {int(a.artifact_id): a for a in account.artifacts}
        rune_overrides: Dict[int, List[Rune]] = {}
        artifact_overrides: Dict[int, List[Artifact]] = {}
        for res in opt.results:
            runes = []
            for slot in sorted(res.runes_by_slot.keys()):
                rid = res.runes_by_slot[slot]
                rune = runes_by_id.get(rid)
                if rune:
                    runes.append(rune)
            rune_overrides[res.unit_id] = runes
            arts: List[Artifact] = []
            for art_type in (1, 2):
                aid = int((res.artifacts_by_type or {}).get(art_type, 0) or 0)
                art = artifacts_by_id.get(aid)
                if art:
                    arts.append(art)
            if arts:
                artifact_overrides[res.unit_id] = arts
        if rune_mode == "rta":
            self._render_flat_grid(
                opt.teams,
                account,
                monster_db,
                assets_dir,
                rune_mode,
                rune_overrides,
                artifact_overrides,
            )
        else:
            self._render_teams(
                opt.teams,
                account,
                monster_db,
                assets_dir,
                rune_mode,
                rune_overrides,
                artifact_overrides,
            )

    def _render_teams(self, teams: List[List[int]], account: AccountData,
                      monster_db: MonsterDB, assets_dir: Path, rune_mode: str,
                      rune_overrides: Optional[Dict[int, List[Rune]]] = None,
                      artifact_overrides: Optional[Dict[int, List[Artifact]]] = None,
                      team_label_prefix: str = "",
                      team_titles: Optional[List[str]] = None):
        self._rta_flat_grid_active = False
        for ti, team in enumerate(teams, start=1):
            team_leader = None
            if team:
                lead_unit = account.units_by_id.get(int(team[0]))
                if lead_unit:
                    ls = monster_db.leader_skill_for(lead_unit.unit_master_id)
                    if ls:
                        area = str(getattr(ls, "area", "") or "")
                        if rune_mode in ("rta", "arena"):
                            if area in ("General", "Arena"):
                                team_leader = ls
                        else:
                            if area in ("General", "Guild"):
                                team_leader = ls

            speed_lead_pct = 0
            if team_leader and str(getattr(team_leader, "stat", "") or "").upper() == "SPD%":
                speed_lead_pct = int(getattr(team_leader, "amount", 0) or 0)

            unit_data: List[Tuple[Unit, str, str, QIcon, List[Rune], List[Artifact], Dict[str, Dict[str, int]], Optional[Relic]]] = []
            for uid in team:
                u = account.units_by_id.get(uid)
                if not u:
                    continue
                name = monster_db.name_for(u.unit_master_id)
                element = monster_db.element_for(u.unit_master_id)
                icon = _icon_for(monster_db, u.unit_master_id, assets_dir)
                if rune_overrides and uid in rune_overrides:
                    equipped = rune_overrides[uid]
                else:
                    equipped = account.equipped_runes_for(uid, rune_mode)
                if artifact_overrides and uid in artifact_overrides:
                    equipped_artifacts = artifact_overrides[uid]
                else:
                    equipped_artifacts = self._equipped_artifacts_for(account, uid, rune_mode)
                stats = compute_unit_stats(
                    u,
                    equipped,
                    speed_lead_pct,
                    int(account.sky_tribe_totem_spd_pct or 0),
                    account.relic_stat_pct(uid),
                )
                leader_bonus = _leader_bonus_for_unit(u, team_leader)
                stat_breakdown = _build_stat_breakdown(
                    unit=u,
                    artifacts=equipped_artifacts,
                    total_with_tower_and_leader=stats,
                    leader_bonus=leader_bonus,
                    sky_tribe_totem_spd_pct=int(account.sky_tribe_totem_spd_pct or 0),
                )
                unit_data.append((u, name, element, icon, equipped, equipped_artifacts, stat_breakdown, account.unit_relics.get(uid)))
            if unit_data:
                if team_titles and (ti - 1) < len(team_titles):
                    title = team_titles[ti - 1]
                else:
                    prefix = team_label_prefix or tr("card.defense", n="").strip()
                    title = f"{prefix} {ti}"
                skills = {int(u.unit_id): _skills_for(account, monster_db, assets_dir, u) for u, *_rest in unit_data}
                self._layout.addWidget(TeamCard(ti, unit_data, assets_dir, title=title,
                                                leader_uid=int(team[0]) if team_leader else 0, skills_by_uid=skills))

    def _render_flat_grid(self, teams: List[List[int]], account: AccountData,
                          monster_db: MonsterDB, assets_dir: Path, rune_mode: str,
                          rune_overrides: Optional[Dict[int, List[Rune]]] = None,
                          artifact_overrides: Optional[Dict[int, List[Artifact]]] = None):
        """Render all units from all teams in a flat RTA grid sorted by SPD."""
        # Store params so we can re-render when the speed lead changes
        self._rta_grid_params = dict(
            teams=teams, account=account, monster_db=monster_db,
            assets_dir=assets_dir, rune_mode=rune_mode,
            rune_overrides=rune_overrides, artifact_overrides=artifact_overrides,
        )
        self._build_speed_lead_buttons(teams, account, monster_db)
        self._lead_bar_widget.setVisible(True)
        self._rta_flat_grid_active = True
        self._rebuild_flat_grid()

    def _rebuild_flat_grid(self) -> None:
        """(Re)build the flat card grid using stored params and current speed lead."""
        # Clear existing grid content only
        while self._layout.count():
            item = self._layout.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.deleteLater()

        p = self._rta_grid_params
        if not p:
            return

        teams = p["teams"]
        account = p["account"]
        monster_db = p["monster_db"]
        assets_dir = p["assets_dir"]
        rune_mode = p["rune_mode"]
        rune_overrides = p["rune_overrides"]
        artifact_overrides = p["artifact_overrides"]
        speed_lead_pct = self._current_speed_lead_pct

        all_units: List[Tuple[Unit, str, str, QIcon, List[Rune], List[Artifact], Dict[str, Dict[str, int]], int, Optional[Relic]]] = []
        for team in teams:
            for uid in team:
                u = account.units_by_id.get(uid)
                if not u:
                    continue
                name = monster_db.name_for(u.unit_master_id)
                element = monster_db.element_for(u.unit_master_id)
                icon = _icon_for(monster_db, u.unit_master_id, assets_dir)
                if rune_overrides and uid in rune_overrides:
                    equipped = rune_overrides[uid]
                else:
                    equipped = account.equipped_runes_for(uid, rune_mode)
                if artifact_overrides and uid in artifact_overrides:
                    equipped_artifacts = artifact_overrides[uid]
                else:
                    equipped_artifacts = self._equipped_artifacts_for(account, uid, rune_mode)
                stats = compute_unit_stats(
                    u,
                    equipped,
                    speed_lead_pct,
                    int(account.sky_tribe_totem_spd_pct or 0),
                    account.relic_stat_pct(uid),
                )
                leader_bonus: Dict[str, int] = {}
                if speed_lead_pct > 0:
                    leader_bonus["SPD"] = int(int(u.base_spd or 0) * speed_lead_pct / 100)
                stat_breakdown = _build_stat_breakdown(
                    unit=u,
                    artifacts=equipped_artifacts,
                    total_with_tower_and_leader=stats,
                    leader_bonus=leader_bonus,
                    sky_tribe_totem_spd_pct=int(account.sky_tribe_totem_spd_pct or 0),
                )
                all_units.append((u, name, element, icon, equipped, equipped_artifacts, stat_breakdown, int(stats.get("SPD", 0)), account.unit_relics.get(uid)))

        all_units.sort(key=lambda e: e[7], reverse=True)

        grid = QGridLayout()
        grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        grid.setSpacing(dp(6))
        for idx, (unit, name, element, icon, runes, artifacts, stats, _spd, relic) in enumerate(all_units):
            row, col = divmod(idx, int(self._rta_grid_columns))
            card = MonsterCard(
                unit, name, element, icon, runes, stats, assets_dir,
                equipped_artifacts=artifacts, relic=relic,
                skills=_skills_for(account, monster_db, assets_dir, unit),
            )
            card.setMaximumWidth(dp(420))
            grid.addWidget(card, row, col)
        container = QWidget()
        container.setLayout(grid)
        self._layout.addWidget(container)

    def _set_rta_grid_columns(self, columns: int) -> None:
        new_columns = max(_RTA_GRID_MIN_COLUMNS, min(_RTA_GRID_MAX_COLUMNS, int(columns)))
        if new_columns == int(self._rta_grid_columns):
            return
        self._rta_grid_columns = int(new_columns)
        if self._rta_flat_grid_active:
            self._rebuild_flat_grid()

    # ── speed-lead buttons (RTA flat grid) ────────────────────
    def _build_speed_lead_buttons(self, teams: List[List[int]],
                                   account: AccountData, monster_db: MonsterDB) -> None:
        for btn in self._lead_buttons:
            self._lead_bar.removeWidget(btn)
            btn.deleteLater()
        self._lead_buttons.clear()
        self._current_speed_lead_pct = 0

        # Collect unique speed leads from the optimization's units
        all_uids = [uid for team in teams for uid in team]
        leads: Dict[int, List[str]] = {}
        for uid in all_uids:
            unit = account.units_by_id.get(uid)
            if not unit:
                continue
            pct = monster_db.rta_speed_lead_percent_for(unit.unit_master_id)
            if pct > 0:
                name = monster_db.name_for(unit.unit_master_id)
                leads.setdefault(pct, []).append(name)

        btn_none = QPushButton(tr("rta.no_lead"))
        btn_none.setProperty("chip", True)
        btn_none.setCheckable(True)
        btn_none.setChecked(True)
        btn_none.clicked.connect(lambda: self._on_lead_clicked(0, btn_none))
        self._lead_bar.insertWidget(self._lead_bar.count() - 1, btn_none)
        self._lead_buttons.append(btn_none)

        for pct in sorted(leads.keys(), reverse=True):
            names = leads[pct]
            label = ", ".join(sorted(set(names)))
            if len(label) > 30:
                label = label[:29] + "…"
            btn = QPushButton(f"{label} ({pct}%)")
            btn.setProperty("chip", True)
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, p=pct, b=btn: self._on_lead_clicked(p, b))
            self._lead_bar.insertWidget(self._lead_bar.count() - 1, btn)
            self._lead_buttons.append(btn)

    def _on_lead_clicked(self, pct: int, clicked_btn: QPushButton) -> None:
        self._current_speed_lead_pct = pct
        for btn in self._lead_buttons:
            is_active = btn is clicked_btn
            btn.setChecked(is_active)
        self._rebuild_flat_grid()


    def _equipped_artifacts_for(self, account: AccountData, unit_id: int, rune_mode: str) -> List[Artifact]:
        arts = account.equipped_artifacts_for(int(unit_id), rune_mode, fill_missing_from_pve=False)
        return [arts[t] for t in (1, 2) if t in arts]


# ── module-level helper ──────────────────────────────────────
def _icon_for(monster_db: MonsterDB, master_id: int, assets_dir: Path) -> QIcon:
    rel = monster_db.icon_path_for(master_id)
    if not rel:
        return QIcon()
    path = monster_db.asset_path(rel, assets_dir)
    return QIcon(str(path)) if path is not None else QIcon()
