from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from desktop_app.domain.artifact_effects import ARTIFACT_MAIN_FOCUS_BY_EFFECT_ID, artifact_effect_text
from desktop_app.domain.models import AccountData, Artifact, Rune, Unit
from desktop_app.domain.monster_db import MonsterDB, MonsterInfo
from desktop_app.domain.presets import EFFECT_ID_TO_MAINSTAT_KEY, SET_NAMES
from desktop_app.engine.efficiency import rune_efficiency, rune_efficiency_max
from desktop_app.i18n import tr
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.relic_overview_widget import _main_property_text, _unique_property_text, relic_icon
from desktop_app.ui.siege_cards_widget import _artifact_quality_tier, _artifact_type_icon
from desktop_app.ui.widgets import chips as chip_kit
from desktop_app.ui.widgets.unit_slot_card import element_colour

_PCT_KEYS = {"HP%", "ATK%", "DEF%", "CR", "CD", "RES", "ACC"}
_QUALITY_BASE_NAME = {
    1: "Normal",
    2: "Magic",
    3: "Rare",
    4: "Hero",
    5: "Legend",
    6: "Legend",
    11: "Normal",
    12: "Magic",
    13: "Rare",
    14: "Hero",
    15: "Legend",
    16: "Legend",
}
_ANCIENT_CLASS_IDS = {11, 12, 13, 14, 15, 16}


def _stat_label(eff_id: int, value: object) -> str:
    key = EFFECT_ID_TO_MAINSTAT_KEY.get(int(eff_id or 0), f"#{eff_id}")
    base = key.rstrip("%")
    try:
        v = float(value)  # type: ignore[arg-type]
        val = str(int(v)) if abs(v - int(v)) < 1e-9 else f"{v:.1f}"
    except Exception:
        val = str(value)
    suffix = "%" if key in _PCT_KEYS else ""
    return f"{base} +{val}{suffix}"


def _quality_class_id(rune: Rune) -> int:
    origin = int(getattr(rune, "origin_class", 0) or 0)
    return origin if origin else int(rune.rune_class or 0)


def _quality_text(rune: Rune) -> str:
    cls_id = _quality_class_id(rune)
    base = _QUALITY_BASE_NAME.get(cls_id, f"{tr('ui.class_short')} {cls_id}")
    if cls_id in _ANCIENT_CLASS_IDS:
        return tr("rune_opt.quality_ancient", quality=base)
    return base


def _substats_text(rune: Rune) -> str:
    parts: list[str] = []
    for sec in (rune.sec_eff or []):
        if not sec:
            continue
        eff_id = int(sec[0] or 0) if len(sec) > 0 else 0
        base = int(sec[1] or 0) if len(sec) > 1 else 0
        gemmed = int(sec[2] or 0) if len(sec) > 2 else 0
        grind = int(sec[3] or 0) if len(sec) > 3 else 0
        pct = "%" if EFFECT_ID_TO_MAINSTAT_KEY.get(eff_id, "") in _PCT_KEYS else ""
        total = base + grind
        token = _stat_label(eff_id, total)
        if grind > 0:
            token += f" ({base}+{grind}{pct})"
        if gemmed > 0:
            token += " [Gem]"
        parts.append(token)
    return ", ".join(parts)


def _gem_grind_status(rune: Rune) -> str:
    gemmed = 0
    grinded = 0
    for sec in (rune.sec_eff or []):
        if not sec:
            continue
        gemmed += 1 if (len(sec) > 2 and int(sec[2] or 0) > 0) else 0
        grinded += 1 if (len(sec) > 3 and int(sec[3] or 0) > 0) else 0
    return tr("rune_opt.gem_grind_status", gems=gemmed, grinds=grinded)


def _unit_has_missing_skillups(unit: Unit, skill_max_levels: Dict[int, int]) -> bool:
    """Return True if the unit has at least one upgradeable skill below max level."""
    for skill_id, current_level in (unit.skills or ()):
        max_lvl = skill_max_levels.get(skill_id, 0)
        if max_lvl <= 1:
            continue
        if current_level < max_lvl:
            return True
    return False


def _count_missing_skillups(unit: Unit, skill_max_levels: Dict[int, int]) -> int:
    """Return total number of skill-up points still needed for this unit."""
    total = 0
    for skill_id, current_level in (unit.skills or ()):
        max_lvl = skill_max_levels.get(skill_id, 0)
        if max_lvl <= 1:
            continue
        if current_level < max_lvl:
            total += max_lvl - current_level
    return total


class _MonsterDetailDialog(QDialog):
    """Full detail dialog opened when clicking a monster icon."""

    _ICON_SIZE = 96
    _SKILL_ICON_SIZE = 60

    def __init__(
        self,
        info: MonsterInfo,
        unit: Unit,
        account: AccountData,
        skill_max_levels: Dict[int, int],
        skill_icons: Dict[int, str],
        skill_names: Dict[int, str],
        skill_descriptions: Dict[int, str],
        skill_upgrade_lines: Dict[int, Tuple[str, ...]],
        skill_slots: Dict[int, int],
        monster_db: MonsterDB,
        assets_dir: Path,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._assets_dir = assets_dir
        self._info = info
        self._unit = unit
        self._monster_db = monster_db
        self._skill_max_levels = dict(skill_max_levels or {})
        self._skill_icons = dict(skill_icons or {})
        self._skill_names = dict(skill_names or {})
        self._skill_descriptions = dict(skill_descriptions or {})
        self._skill_upgrade_lines = dict(skill_upgrade_lines or {})
        self._skill_slots = dict(skill_slots or {})
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowMaximizeButtonHint
            | Qt.WindowMinimizeButtonHint
        )
        self.setWindowTitle(str(info.name or ""))
        screen = None
        if parent is not None and parent.window() is not None and parent.window().windowHandle() is not None:
            screen = parent.window().windowHandle().screen()
        if screen is None:
            screen = QApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            max_w = max(dp(860), int(avail.width() * 0.98))
            max_h = max(dp(620), int(avail.height() * 0.96))
            target_h = max(dp(700), int(avail.height() * 0.90))
            self.setMaximumSize(max_w, max_h)
            self.setMinimumSize(min(dp(980), max_w), min(dp(700), max_h))
            self.resize(min(dp(1100), max_w), min(target_h, max_h))
        else:
            self.setMinimumSize(dp(980), dp(700))
            self.resize(dp(1100), dp(880))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(dp(24), dp(20), dp(24), dp(16))
        root.setSpacing(dp(18))
        scroll.setWidget(content)
        outer.addWidget(scroll)

        # ── Header ────────────────────────────────────────────────────────────────────────
        element = str(info.element or "").lower()
        elem_color = element_colour(element).name()

        header_frame = QFrame()
        header_frame.setObjectName("detailHeader")
        header_frame.setStyleSheet(
            f"QFrame#detailHeader {{ background: {_theme.C['bg_mid']}; "
            f"border-radius: {dp(12)}px; border: none; }}"
        )
        header_h = QHBoxLayout(header_frame)
        header_h.setContentsMargins(dp(16), dp(16), dp(16), dp(16))
        header_h.setSpacing(dp(14))

        # Thin element color accent bar
        accent_bar = QFrame()
        accent_bar.setFixedWidth(dp(4))
        accent_bar.setStyleSheet(
            f"background: {elem_color}; border-radius: {dp(2)}px; border: none;"
        )
        header_h.addWidget(accent_bar)

        # Monster icon with element-colored border
        icon_size = dp(self._ICON_SIZE)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(icon_size, icon_size)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet(
            f"border: 2px solid {elem_color}; border-radius: {dp(8)}px; "
            f"background: {_theme.C['bg']};"
        )
        px = self._load_monster_pixmap(info, assets_dir)
        if px:
            pad = dp(4)
            icon_lbl.setPixmap(
                px.scaled(icon_size - pad, icon_size - pad, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        header_h.addWidget(icon_lbl)

        # Name + metadata column
        name_col = QVBoxLayout()
        name_col.setSpacing(dp(5))

        name_lbl = QLabel(str(info.name or ""))
        name_lbl.setStyleSheet(
            f"font-size: 16pt; font-weight: bold; color: {_theme.C['text']}; border: none;"
        )
        name_col.addWidget(name_lbl)

        level = int(getattr(unit, "unit_level", 0) or 0)
        unit_class = int(getattr(unit, "unit_class", 0) or 0)
        meta_parts = []
        if element:
            meta_parts.append(element.capitalize())
        if level:
            meta_parts.append(f"Lv{level}")
        meta_lbl = QLabel("  ·  ".join(meta_parts))
        meta_lbl.setStyleSheet(
            f"font-size: 11pt; color: {_theme.C['text_dim']}; border: none;"
        )
        name_col.addWidget(meta_lbl)

        stars_lbl = QLabel("★" * unit_class + "☆" * max(0, 6 - unit_class))
        stars_lbl.setStyleSheet(
            f"font-size: 13pt; color: {elem_color}; border: none; letter-spacing: 2px;"
        )
        name_col.addWidget(stars_lbl)

        teams = self._team_memberships(unit.unit_id, account)
        if teams:
            teams_h = QHBoxLayout()
            teams_h.setSpacing(dp(6))
            teams_h.setContentsMargins(0, dp(2), 0, 0)
            for t in teams:
                badge = QLabel(t)
                badge.setStyleSheet(
                    f"background: transparent; color: {_theme.C['accent']}; "
                    f"border: 1px solid {_theme.C['accent']}; border-radius: {dp(10)}px; "
                    f"padding: {dp(2)}px {dp(8)}px; font-size: 11pt; font-weight: 600;"
                )
                teams_h.addWidget(badge)
            teams_h.addStretch()
            name_col.addLayout(teams_h)

        name_col.addStretch()
        header_h.addLayout(name_col)
        header_h.addStretch()
        root.addWidget(header_frame)

        # ── Skills ────────────────────────────────────────────────────────────────────────────
        self._add_section_title(root, tr("collection.detail_skills"))

        self._add_skill_forms(root)

        # ── Runes (tabs: PvE / Siege / RTA) ──────────────────────────────────────────────────────
        self._add_section_title(root, tr("collection.detail_runes"))

        rune_tabs = QTabWidget()
        rune_tabs.setDocumentMode(True)
        for tab_label, runes in [
            (tr("collection.detail_tab_pve"),   account.equipped_runes_for(unit.unit_id, "pve")),
            (tr("collection.detail_tab_siege"),  account.equipped_runes_for(unit.unit_id, "siege")),
            ("Arena", account.equipped_runes_for(unit.unit_id, "arena")),
            (tr("collection.detail_tab_rta"),    account.equipped_runes_for(unit.unit_id, "rta")),
        ]:
            rune_tabs.addTab(self._rune_tab(runes), tab_label)
        root.addWidget(rune_tabs)

        # ── Artefakte ───────────────────────────────────────────────────────────────────────────────────────
        art_by_id: Dict[int, Artifact] = {a.artifact_id: a for a in account.artifacts}
        pve_arts = [a for a in account.artifacts if int(a.occupied_id or 0) == int(unit.unit_id)]
        siege_art_ids = account.guild_artifact_equip.get(int(unit.unit_id), [])
        siege_arts = [art_by_id[aid] for aid in siege_art_ids if aid in art_by_id]
        arena_art_ids = getattr(account, "arena_artifact_equip", {}).get(int(unit.unit_id), [])
        arena_arts = [art_by_id[aid] for aid in arena_art_ids if aid in art_by_id]
        rta_art_ids = account.rta_artifact_equip.get(int(unit.unit_id), [])
        rta_arts = [art_by_id[aid] for aid in rta_art_ids if aid in art_by_id]

        self._add_section_title(root, tr("ui.artifacts_title"))

        art_tabs = QTabWidget()
        art_tabs.setDocumentMode(True)
        for tab_label, arts in [
            (tr("collection.detail_tab_pve"),   pve_arts),
            (tr("collection.detail_tab_siege"),  siege_arts),
            ("Arena", arena_arts),
            (tr("collection.detail_tab_rta"),    rta_arts),
        ]:
            art_tabs.addTab(self._artifact_tab(arts), tab_label)
        root.addWidget(art_tabs)

        engraved_relics = [relic for relic in account.relics if unit.unit_id in relic.engraved_units]
        if engraved_relics:
            self._add_section_title(root, tr("rune_opt.subtab_relics"))
            for relic in engraved_relics:
                row = QHBoxLayout()
                graphic = QLabel()
                graphic.setPixmap(relic_icon(relic).pixmap(dp(44), dp(44)))
                row.addWidget(graphic)
                detail = QLabel(
                    f"{_main_property_text(relic)}  ·  +{relic.level}\n{_unique_property_text(relic)}"
                )
                detail.setTextFormat(Qt.PlainText)
                detail.setWordWrap(True)
                row.addWidget(detail, 1)
                root.addLayout(row)

        # ── Close button (außerhalb des Scrollbereichs, immer sichtbar) ──────────────────────────────────
        btn_h = QHBoxLayout()
        btn_h.setContentsMargins(dp(16), dp(8), dp(16), dp(10))
        btn_h.addStretch()
        btns = QDialogButtonBox(QDialogButtonBox.Close)
        btns.button(QDialogButtonBox.Close).setText(tr("btn.close"))
        btns.rejected.connect(self.reject)
        btn_h.addWidget(btns)
        outer.addLayout(btn_h)

    def _add_skill_forms(self, root: QVBoxLayout) -> None:
        forms = self._skill_forms_for_unit()
        if not forms:
            return
        show_form_headers = len(forms) > 1
        for idx, form in enumerate(forms):
            if show_form_headers:
                form_header = QLabel(
                    tr(
                        "collection.detail_form_title",
                        index=idx + 1,
                    )
                )
                form_header.setStyleSheet(
                    f"font-size: 11pt; font-weight: 700; color: {_theme.C['accent']}; border: none;"
                )
                root.addWidget(form_header)
            skills_w = self._skills_row_widget(list(form.get("skills") or []))
            root.addWidget(skills_w)

    def _skill_forms_for_unit(self) -> List[Dict[str, Any]]:
        current_levels_by_skill = {int(sid): int(level) for sid, level in (self._unit.skills or ())}
        slot_level_fallback: Dict[int, int] = {}
        if self._info.skills:
            for sid in self._info.skills:
                sid_i = int(sid)
                slot = int(self._skill_slots.get(sid_i, 0) or 0)
                if slot <= 0:
                    continue
                lvl = int(current_levels_by_skill.get(sid_i, 0) or 0)
                if lvl > 0:
                    slot_level_fallback[slot] = lvl
        forms: List[Dict[str, Any]] = []
        seen_signatures: set[Tuple[Tuple[int, str, str, Tuple[str, ...]], ...]] = set()
        for variant in (self._monster_db.form_variants_for(self._info.com2us_id) or [self._info]):
            skill_rows: List[Tuple[int, int]] = []
            variant_skill_ids = tuple(int(x) for x in (variant.skills or ()))
            if not variant_skill_ids and variant.com2us_id == self._info.com2us_id:
                variant_skill_ids = tuple(int(sid) for sid, _ in (self._unit.skills or ()))
            for sid in variant_skill_ids:
                sid_i = int(sid)
                lvl = int(current_levels_by_skill.get(sid_i, 0) or 0)
                if lvl <= 0:
                    slot = int(self._skill_slots.get(sid_i, 0) or 0)
                    if slot > 0 and slot in slot_level_fallback:
                        lvl = int(slot_level_fallback[slot])
                if lvl <= 0:
                    lvl = 1
                skill_rows.append((sid_i, lvl))
            if skill_rows:
                signature: List[Tuple[int, str, str, Tuple[str, ...]]] = []
                for sid_i, _lvl in skill_rows:
                    slot = int(self._skill_slots.get(int(sid_i), 0) or 0)
                    name = str(self._skill_names.get(int(sid_i), "") or "").strip().lower()
                    desc = str(self._skill_descriptions.get(int(sid_i), "") or "").strip().lower()
                    upgrades = tuple(self._skill_upgrade_lines.get(int(sid_i), ()) or ())
                    signature.append((slot, name, desc, upgrades))
                signature_key = tuple(signature)
                if signature_key in seen_signatures:
                    continue
                seen_signatures.add(signature_key)
                forms.append(
                    {
                        "com2us_id": int(variant.com2us_id or 0),
                        "skills": skill_rows,
                    }
                )
        return forms

    def _skills_row_widget(self, skills: List[Tuple[int, int]]) -> QWidget:
        skills_h = QHBoxLayout()
        skills_h.setSpacing(dp(10))
        for idx, (skill_id, current_level) in enumerate(skills):
            skills_h.addWidget(self._build_skill_card(idx, int(skill_id), int(current_level)))
        skills_h.addStretch()
        skills_w = QWidget()
        skills_w.setLayout(skills_h)
        return skills_w

    def _build_skill_card(self, idx: int, skill_id: int, current_level: int) -> QFrame:
        sz = dp(self._SKILL_ICON_SIZE)
        max_lvl = int(self._skill_max_levels.get(skill_id, 0) or 0)
        card = QFrame()
        card.setObjectName("skillCard")
        card.setStyleSheet(
            f"QFrame#skillCard {{ background: {_theme.C['bg_mid']}; "
            f"border-radius: {dp(10)}px; border: none; }}"
        )
        cv = QVBoxLayout(card)
        cv.setContentsMargins(dp(12), dp(10), dp(12), dp(10))
        cv.setSpacing(dp(6))
        card.setMinimumWidth(dp(205))

        skill_icon_lbl = QLabel()
        skill_icon_lbl.setFixedSize(sz, sz)
        skill_icon_lbl.setAlignment(Qt.AlignCenter)
        icon_filename = str(self._skill_icons.get(skill_id, "") or "").strip().removesuffix(".png")
        loaded = False
        if icon_filename and self._assets_dir:
            path = self._monster_db.asset_path(Path("skills") / f"{icon_filename}.png", self._assets_dir)
            if path is not None:
                skill_icon_lbl.setPixmap(
                    QPixmap(str(path)).scaled(sz, sz, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
                loaded = True
        if not loaded:
            slot = int(self._skill_slots.get(skill_id, idx + 1) or (idx + 1))
            skill_icon_lbl.setText(tr("collection.detail_slot", n=slot))
            skill_icon_lbl.setStyleSheet(
                f"background: {_theme.C['card_bg']}; border-radius: {dp(6)}px; "
                f"color: {_theme.C['text']}; font-weight: bold; border: none;"
            )
        cv.addWidget(skill_icon_lbl, alignment=Qt.AlignHCenter)

        sname = str(self._skill_names.get(skill_id, "") or "")
        nm = QLabel(sname)
        nm.setAlignment(Qt.AlignCenter)
        nm.setWordWrap(True)
        nm.setFixedWidth(max(sz, dp(150)))
        nm.setStyleSheet(
            f"font-size: 11pt; color: {_theme.C['text_dim']}; border: none;"
        )
        cv.addWidget(nm)

        sdesc = str(self._skill_descriptions.get(skill_id, "") or "").strip()
        if sdesc:
            desc_lbl = QLabel(sdesc)
            desc_lbl.setAlignment(Qt.AlignLeft | Qt.AlignTop)
            desc_lbl.setWordWrap(True)
            desc_lbl.setFixedWidth(max(sz, dp(150)))
            desc_lbl.setStyleSheet(
                f"font-size: 11pt; color: {_theme.C['text']}; border: none;"
            )
            cv.addWidget(desc_lbl)

        if max_lvl <= 1:
            lv_text, lv_color = str(current_level), _theme.C["text_dim"]
        elif current_level >= max_lvl:
            lv_text, lv_color = tr("collection.skill_max"), _theme.C["green"]
        else:
            lv_text = tr("collection.skill_level", current=current_level, max=max_lvl)
            lv_color = _theme.C["orange"]
        lv_lbl = QLabel(lv_text)
        lv_lbl.setAlignment(Qt.AlignCenter)
        lv_lbl.setStyleSheet(
            f"font-size: 11pt; font-weight: 700; color: {lv_color}; border: none;"
        )
        cv.addWidget(lv_lbl)

        upgrades = tuple(self._skill_upgrade_lines.get(skill_id, ()) or ())
        if upgrades:
            current_lbl = QLabel(f"Current: Lv.{max(1, int(current_level or 1))}")
            current_lbl.setAlignment(Qt.AlignCenter)
            current_lbl.setStyleSheet(
                f"font-size: 11pt; font-weight: 700; color: {_theme.C['accent']}; border: none;"
            )
            cv.addWidget(current_lbl)

            upgrades_box = QWidget()
            upgrades_v = QVBoxLayout(upgrades_box)
            upgrades_v.setContentsMargins(0, 0, 0, 0)
            upgrades_v.setSpacing(dp(2))
            for i, line in enumerate(upgrades):
                target_level = i + 2
                row = QLabel(f"Lv.{target_level} {line}")
                row.setWordWrap(True)
                if target_level == int(current_level or 0):
                    row.setStyleSheet(
                        f"font-size: 11pt; font-weight: 700; color: {_theme.C['bg']}; "
                        f"background: {_theme.C['accent']}; border-radius: {dp(4)}px; "
                        f"padding: {dp(1)}px {dp(4)}px;"
                    )
                elif target_level < int(current_level or 0):
                    row.setStyleSheet(
                        f"font-size: 11pt; color: {_theme.C['green']}; border: none;"
                    )
                else:
                    row.setStyleSheet(
                        f"font-size: 11pt; color: {_theme.C['text_dim']}; border: none;"
                    )
                upgrades_v.addWidget(row)
            cv.addWidget(upgrades_box)

        return card

    def _add_section_title(self, layout: QVBoxLayout, text: str) -> None:
        """Adds a section header with a hairline separator below."""
        header_w = QWidget()
        hh = QVBoxLayout(header_w)
        hh.setContentsMargins(0, 0, 0, 0)
        hh.setSpacing(dp(6))

        lbl = QLabel(text)
        lbl.setStyleSheet(
            f"font-size: 11pt; font-weight: 700; color: {_theme.C['text']}; border: none;"
        )
        hh.addWidget(lbl)

        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {_theme.C['card_border']}; border: none;")
        hh.addWidget(line)

        layout.addWidget(header_w)

    def _rune_tab(self, runes: list[Rune]) -> QWidget:
        w = QWidget()
        grid = QGridLayout(w)
        grid.setContentsMargins(dp(4), dp(12), dp(4), dp(8))
        grid.setHorizontalSpacing(dp(10))
        grid.setVerticalSpacing(dp(10))
        by_slot: Dict[int, Rune] = {r.slot_no: r for r in runes}
        for idx, slot in enumerate(range(1, 7)):
            row, col = divmod(idx, 3)
            grid.addWidget(self._rune_card(by_slot.get(slot), slot), row, col)
        return w

    def _rune_card(self, rune: Optional[Rune], slot: int) -> QWidget:
        frame = QFrame()
        frame.setObjectName("runeCard")
        frame.setStyleSheet(
            f"QFrame#runeCard {{ border: 1px solid {_theme.C['card_border']}; "
            f"border-radius: {dp(10)}px; background: {_theme.C['bg_mid']}; }}"
        )
        frame.setMinimumWidth(dp(215))
        v = QVBoxLayout(frame)
        v.setSpacing(dp(4))
        v.setContentsMargins(dp(12), dp(10), dp(12), dp(10))

        if rune is None:
            slot_lbl = QLabel(f"{tr('ui.slot')} {slot}")
            slot_lbl.setStyleSheet(
                f"font-size: 11pt; font-weight: 600; color: {_theme.C['text_dim']}; "
                f"background: transparent; border: none;"
            )
            v.addWidget(slot_lbl)
            empty = QLabel(tr("collection.detail_rune_empty"))
            empty.setStyleSheet(
                f"color: {_theme.C['text_dim']}; font-size: 11pt; border: none;"
            )
            v.addWidget(empty)
            v.addStretch()
            return frame

        eff = float(rune_efficiency(rune))
        eff_color = (
            _theme.C["green"] if eff >= 80
            else _theme.C["orange"] if eff >= 60
            else _theme.C["text_dim"]
        )

        # Row 1: Slot label + efficiency value
        row1 = QHBoxLayout()
        row1.setSpacing(dp(4))
        slot_lbl = QLabel(f"{tr('ui.slot')} {slot}")
        slot_lbl.setStyleSheet(
            f"font-size: 11pt; font-weight: 600; color: {_theme.C['text_dim']}; "
            f"background: transparent; border: none;"
        )
        row1.addWidget(slot_lbl)
        row1.addStretch()
        eff_lbl = QLabel(f"{eff:.1f}%")
        eff_lbl.setStyleSheet(
            f"font-size: 11pt; font-weight: 700; color: {eff_color}; "
            f"background: transparent; border: none;"
        )
        row1.addWidget(eff_lbl)
        v.addLayout(row1)

        # Row 2: Set icon + set name + upgrade level
        row2 = QHBoxLayout()
        row2.setSpacing(dp(5))
        set_icon = self._load_set_icon(rune.set_id)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(dp(38), dp(38))
        icon_lbl.setStyleSheet("border: none; background: transparent;")
        if set_icon and not set_icon.isNull():
            icon_lbl.setPixmap(set_icon.pixmap(icon_lbl.size()))
        row2.addWidget(icon_lbl)
        set_name = SET_NAMES.get(rune.set_id, f"Set {rune.set_id}")
        set_lbl = QLabel(set_name)
        set_lbl.setStyleSheet(
            f"font-size: 11pt; font-weight: 600; color: {_theme.C['accent']}; border: none;"
        )
        row2.addWidget(set_lbl)
        upg_lbl = QLabel(f"+{int(rune.upgrade_curr or 0)}")
        upg_lbl.setStyleSheet(
            f"font-size: 11pt; color: {_theme.C['text_dim']}; border: none;"
        )
        row2.addWidget(upg_lbl)
        row2.addStretch()
        v.addLayout(row2)

        # Hairline divider
        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: {_theme.C['card_border']}; border: none;")
        v.addWidget(div)

        # Main stat
        if rune.pri_eff:
            main_lbl = QLabel(_stat_label(rune.pri_eff[0], rune.pri_eff[1]))
            main_lbl.setStyleSheet(
                f"font-size: 12pt; font-weight: bold; color: {_theme.C['text']}; "
                f"border: none; padding: {dp(2)}px 0 {dp(3)}px 0;"
            )
            v.addWidget(main_lbl)

        # Prefix stat
        has_prefix = (
            rune.prefix_eff
            and len(rune.prefix_eff) >= 2
            and int(rune.prefix_eff[0] or 0) > 0
            and int(rune.prefix_eff[1] or 0) > 0
        )
        if has_prefix:
            pfx = QLabel(f"{tr('ui.prefix')}: {_stat_label(rune.prefix_eff[0], rune.prefix_eff[1])}")
            pfx.setStyleSheet(
                f"font-size: 11pt; color: {_theme.C['text_dim']}; border: none;"
            )
            v.addWidget(pfx)

        # Substats
        for sec in (rune.sec_eff or []):
            if not sec:
                continue
            eff_id = int(sec[0] or 0)
            base_val = int(sec[1] or 0) if len(sec) > 1 else 0
            gem_flag = int(sec[2] or 0) if len(sec) > 2 else 0
            grind = int(sec[3] or 0) if len(sec) > 3 else 0
            total = base_val + grind
            pct = "%" if EFFECT_ID_TO_MAINSTAT_KEY.get(eff_id, "") in _PCT_KEYS else ""
            text = _stat_label(eff_id, total)
            if grind > 0:
                text += f" <span style='color:#FFD700;'>({base_val}+{grind}{pct})</span>"
            if gem_flag:
                text = f"<span style='color:#1abc9c'>{text} [Gem]</span>"
            lbl = QLabel(text)
            lbl.setTextFormat(Qt.RichText)
            lbl.setStyleSheet(
                f"font-size: 11pt; color: {_theme.C['text']}; border: none;"
            )
            v.addWidget(lbl)

        return frame

    def _load_set_icon(self, set_id: int) -> Optional[QIcon]:
        name = SET_NAMES.get(set_id, "")
        slug = name.lower().replace(" ", "_") if name else str(set_id)
        icon_path = self._assets_dir / "runes" / "sets" / f"{set_id}_{slug}.png"
        return QIcon(str(icon_path)) if icon_path.exists() else None

    def _artifact_tab(self, artifacts: list[Artifact]) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(dp(4), dp(12), dp(4), dp(8))
        h.setSpacing(dp(12))

        by_type: Dict[int, Artifact] = {a.type_: a for a in artifacts}
        for art_type in (1, 2):
            art = by_type.get(art_type)
            frame = QFrame()
            frame.setObjectName("artifactCard")
            frame.setStyleSheet(
                f"QFrame#artifactCard {{ border: 1px solid {_theme.C['card_border']}; "
                f"border-radius: {dp(10)}px; background: {_theme.C['bg_mid']}; }}"
            )
            v = QVBoxLayout(frame)
            v.setSpacing(dp(4))
            v.setContentsMargins(dp(12), dp(10), dp(12), dp(10))

            kind = tr("artifact.attribute") if art_type == 1 else tr("artifact.type")

            # Header row: kind label + upgrade level
            kind_h = QHBoxLayout()
            kind_h.setSpacing(dp(6))
            icon = _artifact_type_icon(art_type, _artifact_quality_tier(art), art)
            if not icon.isNull():
                graphic = QLabel()
                graphic.setPixmap(icon.pixmap(dp(44), dp(44)))
                kind_h.addWidget(graphic)
            kind_lbl = QLabel(kind)
            kind_lbl.setStyleSheet(
                f"font-size: 11pt; font-weight: 600; color: {_theme.C['text_dim']}; border: none;"
            )
            kind_h.addWidget(kind_lbl)
            if art is not None:
                upg_lbl = QLabel(f"+{int(art.level or 0)}")
                upg_lbl.setStyleSheet(
                    f"font-size: 11pt; color: {_theme.C['text_dim']}; border: none;"
                )
                kind_h.addWidget(upg_lbl)
            kind_h.addStretch()
            v.addLayout(kind_h)

            # Hairline divider
            div = QFrame()
            div.setFixedHeight(1)
            div.setStyleSheet(f"background: {_theme.C['card_border']}; border: none;")
            v.addWidget(div)

            if art is None:
                empty = QLabel(tr("collection.detail_rune_empty"))
                empty.setStyleSheet(
                    f"color: {_theme.C['text_dim']}; font-size: 11pt; border: none;"
                )
                v.addWidget(empty)
                v.addStretch()
                h.addWidget(frame)
                continue

            if art.pri_effect:
                eid = int(art.pri_effect[0] or 0)
                val = art.pri_effect[1] if len(art.pri_effect) > 1 else 0
                focus = ARTIFACT_MAIN_FOCUS_BY_EFFECT_ID.get(eid, "")
                main_text = f"{focus} +{int(val)}" if focus else artifact_effect_text(eid, val)
                main_lbl = QLabel(main_text)
                main_lbl.setStyleSheet(
                    f"font-size: 11pt; font-weight: bold; color: {_theme.C['text']}; "
                    f"border: none; padding: {dp(2)}px 0 {dp(3)}px 0;"
                )
                v.addWidget(main_lbl)

            for sec in (art.sec_effects or []):
                if not sec:
                    continue
                try:
                    eid = int(sec[0] or 0)
                    val = sec[1] if len(sec) > 1 else 0
                except Exception:
                    continue
                lbl = QLabel(f"\u2022 {artifact_effect_text(eid, val)}")
                lbl.setStyleSheet(
                    f"font-size: 11pt; color: {_theme.C['text']}; border: none;"
                )
                v.addWidget(lbl)

            v.addStretch()
            h.addWidget(frame)

        h.addStretch()
        return w

    def _load_monster_pixmap(self, info: MonsterInfo, assets_dir: Path) -> Optional[QPixmap]:
        rel = str(info.icon or "").strip()
        if not rel or not assets_dir:
            return None
        path = self._monster_db.asset_path(rel, assets_dir)
        return QPixmap(str(path)) if path is not None else None

    @staticmethod
    def _team_memberships(unit_id: int, account: AccountData) -> List[str]:
        labels: List[str] = []
        if unit_id in account.rta_active_unit_ids():
            labels.append("RTA")
        for idx, team in enumerate(account.siege_def_teams()):
            if unit_id in team:
                labels.append(f"Siege T{idx + 1}")
        if unit_id in account.arena_def_team():
            labels.append("Arena Def")
        for idx, deck in enumerate(account.arena_offense_decks()):
            if unit_id in deck:
                labels.append(f"Arena Off T{idx + 1}")
        return labels

_ELEMENTS = ("fire", "water", "wind", "light", "dark")
_ARCHETYPES = (("Attack", "ATK"), ("Defense", "DEF"), ("HP", "HP"), ("Support", "Support"))
_SORTS = ("nat", "name", "element", "skillups", "newest")


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
    )


class _MonsterTile(QWidget):
    """Portrait + name; hover fades in the element colour, click opens the detail dialog."""

    W, H = 92, 118

    def __init__(self, owner: "MonsterCollectionWidget", info: MonsterInfo, unit: Unit,
                 pixmap: Optional[QPixmap], missing: int, parent: QWidget):
        super().__init__(parent)
        self._owner = owner
        self.info = info
        self.unit = unit
        self.missing = int(missing)
        self.name = str(info.name or "")
        self.element = str(info.element or "").lower()
        self._elem = element_colour(self.element)
        side = dp(self.W) - 2 * dp(8)
        self._pix = pixmap.scaled(side * 2, side * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation) if pixmap and not pixmap.isNull() else None
        self._t = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._tick)
        self.setFixedSize(dp(self.W), dp(self.H))
        self.setCursor(Qt.PointingHandCursor)
        tip = self.name
        if self.missing:
            tip += "\n" + tr("collection.missing_total", n=self.missing)
        self.setToolTip(tip)
        self.setProperty("hoverCard", True)
        self.setProperty("glowColor", self._elem.name())

    def _tick(self, v) -> None:
        self._t = float(v)
        self.update()

    def _fade(self, to: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._t)
        self._anim.setEndValue(to)
        self._anim.start()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._fade(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._fade(0.0)
        super().leaveEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        c = _theme.C
        t = self._t
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(_mix(QColor(c["card_border"]), self._elem, t), 1))
        p.setBrush(_mix(QColor(c["card_bg"]), QColor(c["bg_mid"]), t))
        p.drawRoundedRect(r, dp(10), dp(10))

        pad = dp(8)
        side = self.width() - 2 * pad
        port = QRectF(pad, pad, side, side)
        path = QPainterPath()
        path.addRoundedRect(port, dp(8), dp(8))
        p.fillPath(path, QColor(c["bg_input"]))
        if self._pix is not None:
            grow = side * 0.06 * t
            p.save()
            p.setClipPath(path)
            p.drawPixmap(port.adjusted(-grow, -grow, grow, grow), self._pix, QRectF(self._pix.rect()))
            p.restore()
        p.setPen(QPen(self._elem, dp(2)))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)

        small = QFont(self.font())
        small.setPixelSize(dp(11))
        small.setBold(True)
        p.setFont(small)
        if self.missing:
            self._badge(p, QRectF(port.left() + dp(3), port.top() + dp(3), 0, dp(16)),
                        f"+{self.missing}", QColor(c["orange"]), QColor("#1a1206"))
        if int(self.info.awaken_level or 0) >= 2:
            self._badge(p, QRectF(port.right() - dp(3), port.bottom() - dp(19), 0, dp(16)),
                        "2A", QColor(c["purple"]), QColor("#ffffff"), right=True)

        name_font = QFont(self.font())
        name_font.setPixelSize(dp(12))
        name_font.setBold(t > 0.5)
        p.setFont(name_font)
        p.setPen(_mix(QColor(c["text_dim"]), QColor(c["text"]), t))
        text_rect = QRectF(dp(4), port.bottom() + dp(4), self.width() - dp(8), self.height() - port.bottom() - dp(6))
        p.drawText(text_rect, Qt.AlignHCenter | Qt.AlignTop,
                   QFontMetrics(name_font).elidedText(self.name, Qt.ElideRight, int(text_rect.width())))
        p.end()

    @staticmethod
    def _badge(p: QPainter, anchor: QRectF, text: str, bg: QColor, fg: QColor, right: bool = False) -> None:
        w = p.fontMetrics().horizontalAdvance(text) + dp(10)
        x = anchor.left() - w if right else anchor.left()
        box = QRectF(x, anchor.top(), w, anchor.height())
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(box, box.height() / 2, box.height() / 2)
        p.setPen(fg)
        p.drawText(box, Qt.AlignCenter, text)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._owner._open_detail(self)
        super().mousePressEvent(event)


class _TileGrid(QWidget):
    """Lays the visible tiles out in as many columns as fit; hidden tiles stay parked."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._tiles: List[_MonsterTile] = []

    def set_tiles(self, tiles: List[_MonsterTile]) -> None:
        self._tiles = tiles
        self._relayout()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._relayout()

    def _relayout(self) -> None:
        if not self._tiles:
            self.setMinimumHeight(0)
            return
        gap = dp(8)
        tw, th = self._tiles[0].width(), self._tiles[0].height()
        cols = max(1, (self.width() + gap) // (tw + gap))
        step_x = (self.width() - tw) / (cols - 1) if cols > 1 else 0  # justify columns to the full width
        for i, tile in enumerate(self._tiles):
            tile.move(round((i % cols) * step_x), (i // cols) * (th + gap))
        rows = (len(self._tiles) + cols - 1) // cols
        self.setMinimumHeight(rows * (th + gap))


class MonsterCollectionWidget(QWidget):
    """Owned 6★ awakened monsters as a filterable tile grid."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._account: Optional[AccountData] = None
        self._monster_db: Optional[MonsterDB] = None
        self._assets_dir: Optional[Path] = None
        self._tiles: List[_MonsterTile] = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(dp(12), dp(12), dp(12), dp(8))
        outer.setSpacing(dp(10))

        top = QHBoxLayout()
        top.setSpacing(dp(10))
        self._search = QLineEdit()
        self._search.setClearButtonEnabled(True)
        self._search.setFixedWidth(dp(440))
        self._search.textChanged.connect(self._apply_filters)
        top.addWidget(self._search)
        self._sort = QComboBox()
        self._sort.currentIndexChanged.connect(self._apply_filters)
        top.addWidget(self._sort)
        top.addStretch(1)
        self._count_label = QLabel("")
        self._count_label.setStyleSheet(f"color: {_theme.C['text_dim']};")
        top.addWidget(self._count_label)
        outer.addLayout(top)

        chips = chip_kit.FlowLayout(spacing=dp(6))
        self._elem_chips: Dict[str, QPushButton] = {}
        for elem in _ELEMENTS:
            self._elem_chips[elem] = chip_kit.chip(chips, "", self._apply_filters, chip_kit.dot_icon(element_colour(elem), dp(10)))
        chip_kit.divider(chips)
        self._nat_chips: Dict[int, QPushButton] = {}
        for stars in (5, 4, 3, 2, 1):
            self._nat_chips[stars] = chip_kit.chip(chips, f"{stars}★", self._apply_filters)
        chip_kit.divider(chips)
        self._arch_chips: Dict[str, QPushButton] = {}
        for arch, label in _ARCHETYPES:
            self._arch_chips[arch] = chip_kit.chip(chips, label, self._apply_filters)
        chip_kit.divider(chips)
        self._chip_2a = chip_kit.chip(chips, "2A", self._apply_filters)
        self._chip_skillups = chip_kit.chip(chips, "", self._apply_filters)
        self._reset_btn = chip_kit.chip(chips, "", self._reset_filters, checkable=False)
        policy = self._reset_btn.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self._reset_btn.setSizePolicy(policy)
        outer.addLayout(chips)

        self._hint = QLabel("")
        self._hint.setAlignment(Qt.AlignCenter)
        self._hint.setStyleSheet(f"color: {_theme.C['text_dim']}; font-size: 12pt; padding: {dp(40)}px;")
        outer.addWidget(self._hint)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._grid = _TileGrid()
        self._scroll.setWidget(self._grid)
        outer.addWidget(self._scroll, 1)

        self.retranslate()

    # ── context / texts ──────────────────────────────────────
    def set_context(self, account: Optional[AccountData], monster_db: MonsterDB, assets_dir: Path) -> None:
        self._account = account
        self._monster_db = monster_db
        self._assets_dir = Path(assets_dir)
        self._build_tiles()
        self.retranslate()

    def retranslate(self) -> None:
        self._search.setPlaceholderText(tr("collection.search"))
        current = self._sort.currentIndex()
        self._sort.blockSignals(True)
        self._sort.clear()
        for key in _SORTS:
            self._sort.addItem(tr(f"collection.sort.{key}"), key)
        self._sort.setCurrentIndex(max(0, current))
        self._sort.blockSignals(False)
        counts: Dict[str, int] = {}
        for tile in self._tiles:
            counts[tile.element] = counts.get(tile.element, 0) + 1
        for elem, btn in self._elem_chips.items():
            btn.setText(f"{tr(f'collection.elem.{elem}')}  {counts.get(elem, 0)}")
        nats = {int(tile.info.natural_stars or 0) for tile in self._tiles}
        for stars, btn in self._nat_chips.items():
            btn.setVisible(not self._tiles or stars in nats)
        self._chip_skillups.setText(tr("collection.filter_missing_skillups"))
        self._reset_btn.setText(tr("collection.reset"))
        self._apply_filters()

    # ── tiles ────────────────────────────────────────────────
    def _build_tiles(self) -> None:
        for tile in self._tiles:
            tile.deleteLater()
        self._tiles = []
        if not self._account or not self._monster_db:
            return
        db, acc = self._monster_db, self._account
        self._skill_max = {**db.skill_max_levels, **acc.skill_max_levels}
        self._skill_icons = {**db.skill_icons, **acc.skill_icons}
        for unit in acc.units_by_id.values():
            if int(unit.unit_class or 0) < 6:
                continue
            info = db.get(int(unit.unit_master_id or 0))
            if info is None or int(info.awaken_level or 0) <= 0 or int(info.natural_stars or 0) <= 0:
                continue
            tile = _MonsterTile(self, info, unit, self._monster_pixmap(info),
                                _count_missing_skillups(unit, self._skill_max), self._grid)
            tile.hide()
            self._tiles.append(tile)

    def _apply_filters(self, *_args) -> None:
        if not self._tiles:
            self._grid.set_tiles([])
            self._count_label.setText("")
            self._hint.setText(tr("collection.no_import") if not self._account else tr("collection.none"))
            self._hint.show()
            self._reset_btn.setVisible(False)
            return
        needle = self._search.text().strip().lower()
        elems = chip_kit.checked(self._elem_chips)
        nats = chip_kit.checked(self._nat_chips)
        archs = chip_kit.checked(self._arch_chips)
        only_2a = self._chip_2a.isChecked()
        only_missing = self._chip_skillups.isChecked()

        def keep(t: _MonsterTile) -> bool:
            return (
                (not needle or needle in t.name.lower())
                and (not elems or t.element in elems)
                and (not nats or int(t.info.natural_stars or 0) in nats)
                and (not archs or str(t.info.archetype or "") in archs)
                and (not only_2a or int(t.info.awaken_level or 0) >= 2)
                and (not only_missing or t.missing > 0)
            )

        order = {e: i for i, e in enumerate(_ELEMENTS)}
        sort_key = {
            "nat": lambda t: (-int(t.info.natural_stars or 0), order.get(t.element, 9), t.name.lower()),
            "name": lambda t: (t.name.lower(), order.get(t.element, 9)),
            "element": lambda t: (order.get(t.element, 9), -int(t.info.natural_stars or 0), t.name.lower()),
            "skillups": lambda t: (-t.missing, -int(t.info.natural_stars or 0), t.name.lower()),
            "newest": lambda t: -int(t.unit.unit_id or 0),
        }[self._sort.currentData() or "nat"]
        shown = sorted((t for t in self._tiles if keep(t)), key=sort_key)
        shown_ids = {id(t) for t in shown}
        for tile in self._tiles:
            tile.setVisible(id(tile) in shown_ids)
        self._grid.set_tiles(shown)

        missing = sum(t.missing for t in shown)
        text = tr("collection.count", shown=len(shown), total=len(self._tiles))
        if missing:
            text += "  ·  " + tr("collection.missing_total", n=missing)
        self._count_label.setText(text)
        self._hint.setText(tr("collection.no_match"))
        self._hint.setVisible(not shown)
        self._reset_btn.setVisible(bool(needle or elems or nats or archs or only_2a or only_missing))

    def _reset_filters(self) -> None:
        chip_kit.uncheck_all([*self._elem_chips.values(), *self._nat_chips.values(), *self._arch_chips.values(),
                              self._chip_2a, self._chip_skillups])
        self._search.blockSignals(True)
        self._search.clear()
        self._search.blockSignals(False)
        self._apply_filters()

    def _open_detail(self, tile: _MonsterTile) -> None:
        if not (self._account and self._monster_db and self._assets_dir):
            return
        db = self._monster_db
        _MonsterDetailDialog(
            info=tile.info,
            unit=tile.unit,
            account=self._account,
            skill_max_levels=self._skill_max,
            skill_icons=self._skill_icons,
            skill_names=dict(db.skill_names),
            skill_descriptions=dict(db.skill_descriptions),
            skill_upgrade_lines=dict(db.skill_upgrade_lines),
            skill_slots=dict(db.skill_slots),
            monster_db=db,
            assets_dir=self._assets_dir,
            parent=self,
        ).exec()

    def _monster_pixmap(self, info: MonsterInfo) -> Optional[QPixmap]:
        rel = str(info.icon or "").strip()
        if not self._assets_dir or not rel:
            return None
        p = Path(self._assets_dir) / rel
        return QPixmap(str(p)) if p.exists() else None
