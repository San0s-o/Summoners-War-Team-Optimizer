"""Info sheet of one owned monster: worn equipment per game mode as in the game, and its skills."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout,
    QWidget,
)

from desktop_app.domain.models import AccountData, Unit, compute_unit_stats
from desktop_app.domain.monster_db import MonsterDB, MonsterInfo
from desktop_app.i18n import tr
from desktop_app.ui import artifact_optimization_widget as artifact_cards
from desktop_app.ui import rune_optimization_widget as rune_cards
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.siege_cards_widget import (
    RuneStar, _build_stat_breakdown, _icon_for, _relic_tier_colour, _relic_tooltip, _set_chips,
)
from desktop_app.ui.widgets.card_grid import CardGridView, CardListModel, eff_colour
from desktop_app.ui.widgets.chips import FlowLayout
from desktop_app.ui.widgets.close_button import _mix
from desktop_app.ui.widgets.def_board import pill_style
from desktop_app.ui.widgets.team_panel import STATS, StatTile, label_style
from desktop_app.ui.widgets.unit_build_editor_widget import SegmentedChoice
from desktop_app.ui.widgets.unit_slot_card import _Portrait, element_colour


class _CardStrip(CardGridView):
    """The cards of the inventory pages, as high as its rows: the sheet scrolls, not the grid."""

    _count = 0
    _columns: Tuple[int, ...] = (1,)

    def __init__(self, columns: Tuple[int, ...], min_card_width: int, card_height: int, tooltip_fn):
        super().__init__(min_card_width, card_height)
        self._columns = columns  # allowed columns, widest first
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        edge = -(self.gap // 2)  # the grid keeps half a gap beside the cards and a whole one below them
        self.setViewportMargins(edge, 0, edge, -self.gap)
        self._cards = CardListModel(tooltip_fn, self)
        self.setModel(self._cards)

    def set_rows(self, rows: List[Any]) -> None:
        self._count = len(rows)
        self._cards.set_rows(rows)
        self._fit_grid()

    def _fit_grid(self) -> None:
        avail = max(self._min_w, self.viewport().width() - dp(2))
        cols = next((n for n in self._columns if n * (self._min_w + self.gap) <= avail), 1)
        self.setGridSize(QSize(avail // cols, self._card_h + self.gap))
        self.setFixedHeight(max(0, -(-self._count // cols) * self.gridSize().height() - self.gap))

    def wheelEvent(self, event) -> None:  # noqa: N802
        event.ignore()


class MonsterDetailDialog(QDialog):
    def __init__(self, info: MonsterInfo, unit: Unit, account: AccountData, monster_db: MonsterDB, assets_dir: Path,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._info, self._unit, self._account = info, unit, account
        self._monster_db, self._assets_dir = monster_db, Path(assets_dir)
        self._skill_max_levels = {**monster_db.skill_max_levels, **account.skill_max_levels}
        self._skill_icons = {**monster_db.skill_icons, **account.skill_icons}
        self.setWindowFlags(self.windowFlags() | Qt.WindowMaximizeButtonHint | Qt.WindowMinimizeButtonHint)
        self.setWindowTitle(str(info.name or ""))
        avail = (parent.screen() if parent is not None else QApplication.primaryScreen()).availableGeometry()
        max_w, max_h = int(avail.width() * 0.98), int(avail.height() * 0.96)
        self.setMinimumSize(min(dp(1010), max_w), min(dp(600), max_h))
        self.resize(min(dp(1260), max_w), min(int(avail.height() * 0.90), max_h))
        self.setStyleSheet(label_style())

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll, 1)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(dp(20), dp(18), dp(20), dp(10))
        root.setSpacing(dp(12))
        scroll.setWidget(content)

        root.addWidget(self._build_header())
        self._runes = _CardStrip((6, 3, 2), dp(300), dp(244), rune_cards._row_tooltip)
        self._runes.setItemDelegate(rune_cards._RuneCardDelegate(self._runes, None))
        root.addWidget(self._runes)
        row = QHBoxLayout()
        row.setSpacing(dp(10))
        self._artifacts = _CardStrip((2,), dp(360), dp(248), artifact_cards._row_tooltip)
        self._artifacts.setItemDelegate(artifact_cards._ArtifactCardDelegate(self._artifacts, None))
        row.addWidget(self._artifacts, 2, Qt.AlignTop)
        self._relic = QLabel()
        self._relic.setTextFormat(Qt.RichText)
        self._relic.setAlignment(Qt.AlignTop)
        self._relic.setWordWrap(True)
        row.addWidget(self._relic, 1)
        root.addLayout(row)
        self._add_skills(root)
        root.addStretch(1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.setContentsMargins(dp(16), dp(8), dp(16), dp(10))
        buttons.button(QDialogButtonBox.Close).setText(tr("btn.close"))
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)
        self._show_mode()

    # ── header ───────────────────────────────────────────────
    def _build_header(self) -> QFrame:
        c, info, unit = _theme.C, self._info, self._unit
        element = str(info.element or "").lower()
        accent = element_colour(element)
        frame = QFrame()
        frame.setObjectName("detailHeader")
        frame.setStyleSheet(
            f"QFrame#detailHeader {{ background: qlineargradient(x1:0, y1:0, x2:0.6, y2:1,"
            f" stop:0 {_mix(QColor(c['card_bg']), accent, 0.26).name()}, stop:1 {c['card_bg']});"
            f" border: 1px solid {c['card_border']}; border-radius: {dp(13)}px; }}"
        )
        head = QHBoxLayout(frame)
        head.setContentsMargins(dp(16), dp(14), dp(16), dp(14))
        head.setSpacing(dp(20))
        self._star = RuneStar(self._assets_dir, {}, 190)
        head.addWidget(self._star, 0, Qt.AlignVCenter)

        about = QVBoxLayout()
        about.setSpacing(dp(12))
        head.addLayout(about, 2)
        about.addStretch(1)
        who = QHBoxLayout()
        who.setSpacing(dp(14))
        about.addLayout(who)
        portrait = _Portrait()
        portrait.setCursor(Qt.ArrowCursor)
        portrait.setFixedSize(dp(88), dp(88))
        portrait.set_unit(_icon_for(self._monster_db, unit.unit_master_id, self._assets_dir), accent)
        who.addWidget(portrait, 0, Qt.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(dp(4))
        who.addLayout(texts, 1)
        name = QLabel(str(info.name or ""))
        name.setStyleSheet("font-size: 18pt; font-weight: 700;")
        name.setWordWrap(True)
        texts.addWidget(name)
        stars = int(unit.unit_class or 0)
        meta = QLabel(
            f"{tr(f'collection.elem.{element}')} · Lv {int(unit.unit_level or 0)} &nbsp;"
            f"<span style='color:#ffc94d'>{'★' * stars}</span>")
        meta.setObjectName("dim")
        texts.addWidget(meta)
        teams_box = QWidget()
        teams = FlowLayout(teams_box, spacing=dp(6))
        for label in self._team_memberships(unit.unit_id, self._account):
            badge = QLabel(label)
            badge.setStyleSheet(pill_style(c["accent"]))
            teams.addWidget(badge)
        texts.addWidget(teams_box)
        texts.addStretch(1)
        sets_box = QWidget()
        self._sets = FlowLayout(sets_box, spacing=dp(6))
        about.addWidget(sets_box)
        about.addStretch(1)

        values = QVBoxLayout()
        values.setSpacing(dp(12))
        head.addLayout(values, 3)
        values.addStretch(1)
        top = QHBoxLayout()
        self._mode = SegmentedChoice([("PvE", "pve"), ("Siege", "siege"), ("Arena", "arena"), ("RTA", "rta")])
        self._mode.currentIndexChanged.connect(self._show_mode)
        top.addWidget(self._mode, 1)
        average = QLabel(tr("card.eff_average"))
        average.setObjectName("dim")
        top.addWidget(average)
        self._efficiency = QLabel()
        top.addWidget(self._efficiency)
        values.addLayout(top)
        grid = QGridLayout()
        grid.setSpacing(dp(6))
        self._tiles = [StatTile(stat) for stat in STATS]
        for i, tile in enumerate(self._tiles):
            grid.addWidget(tile, *divmod(i, 4))
            grid.setColumnStretch(i % 4, 1)
        values.addLayout(grid)
        values.addStretch(1)
        return frame

    def _show_mode(self, *_args) -> None:
        """Everything the monster wears in the chosen game mode."""
        mode, uid, account = self._mode.currentData(), int(self._unit.unit_id), self._account
        runes = account.equipped_runes_for(uid, mode)
        artifacts = [art for _kind, art in sorted(account.equipped_artifacts_for(uid, mode).items())]
        self._star.set_runes({int(r.slot_no or 0): r for r in runes}, rta=mode == "rta")
        while self._sets.count():
            old = self._sets.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        for chip in _set_chips(runes, self._assets_dir):
            self._sets.addWidget(chip)

        rune_rows = [rune_cards._build_row(r, "") for r in runes]
        artifact_rows = [artifact_cards._build_row(a, "") for a in artifacts]
        for card in (*rune_rows, *artifact_rows):
            card.monster_uid = 0  # the sheet already says who wears them
        self._runes.set_rows(rune_rows)
        self._artifacts.set_rows(artifact_rows)
        average = sum(r.eff for r in rune_rows) / len(rune_rows) if rune_rows else 0.0
        self._efficiency.setText(f"{average:.1f}%" if rune_rows else "–")
        self._efficiency.setStyleSheet(f"font-size: 13.5pt; font-weight: 700; color: {eff_colour(average).name()};")

        stats = _build_stat_breakdown(
            self._unit, artifacts, compute_unit_stats(self._unit, runes, relic_pct=account.relic_stat_pct(uid)), {})
        for stat, tile in zip(STATS, self._tiles):
            tile.set_value(stats[stat]["total"], stats[stat]["base"])
        relic = account.unit_relics.get(uid)
        self._relic.setVisible(relic is not None)
        if relic is not None:
            c = _theme.C
            self._relic.setText(_relic_tooltip(relic, {stat: v["battle"] for stat, v in stats.items()}))
            self._relic.setStyleSheet(
                f"background: {c['card_bg']}; border: 1px solid {c['card_border']}; border-radius: {dp(10)}px;"
                f" border-left: {dp(4)}px solid {_relic_tier_colour(relic)}; padding: {dp(10)}px {dp(12)}px;")

    # ── skills ───────────────────────────────────────────────
    def _add_skills(self, root: QVBoxLayout) -> None:
        forms = self._skill_forms()
        for number, skills in enumerate(forms, start=1):
            if len(forms) > 1:
                title = QLabel(tr("collection.detail_form_title", index=number))
                title.setObjectName("panelTitle")
                root.addWidget(title)
            grid = QGridLayout()
            grid.setSpacing(dp(10))
            columns = 4 if len(skills) == 4 else 3
            for i, (skill_id, level) in enumerate(skills):
                grid.addWidget(self._skill_card(skill_id, level), *divmod(i, columns))
            for i in range(columns):
                grid.setColumnStretch(i, 1)
            root.addLayout(grid)

    def _skill_forms(self) -> List[List[Tuple[int, int]]]:
        """(skill id, level) per form of the monster; the other form takes the level of the same skill slot."""
        db = self._monster_db
        levels = {int(sid): int(level) for sid, level in (self._unit.skills or ())}
        level_by_slot = {db.skill_slots.get(sid, 0): levels[sid] for sid in map(int, self._info.skills or ()) if levels.get(sid)}
        level_by_slot.pop(0, None)
        forms: Dict[tuple, List[Tuple[int, int]]] = {}
        for variant in db.form_variants_for(self._info.com2us_id) or [self._info]:
            ids = [int(sid) for sid in variant.skills or ()]
            if not ids and variant.com2us_id == self._info.com2us_id:
                ids = list(levels)
            if not ids:
                continue
            # forms that only differ in their ids are shown once
            look = tuple((db.skill_slots.get(sid, 0), str(db.skill_names.get(sid) or "").strip().lower(),
                          str(db.skill_descriptions.get(sid) or "").strip().lower(),
                          tuple(db.skill_upgrade_lines.get(sid) or ())) for sid in ids)
            forms.setdefault(look, [
                (sid, levels.get(sid) or level_by_slot.get(db.skill_slots.get(sid, 0)) or 1) for sid in ids])
        return list(forms.values())

    def _skill_card(self, skill_id: int, level: int) -> QFrame:
        c, db = _theme.C, self._monster_db
        max_level = int(self._skill_max_levels.get(skill_id, 0) or 0)
        card = QFrame()
        card.setObjectName("skillCard")
        card.setStyleSheet(
            f"QFrame#skillCard {{ background: {c['card_bg']}; border: 1px solid {c['card_border']}; border-radius: {dp(10)}px; }}")
        col = QVBoxLayout(card)
        col.setContentsMargins(dp(12), dp(12), dp(12), dp(12))
        col.setSpacing(dp(9))
        head = QHBoxLayout()
        head.setSpacing(dp(12))
        col.addLayout(head)
        side = dp(52)
        icon = QLabel()
        icon.setFixedSize(side, side)
        file = str(self._skill_icons.get(skill_id, "") or "").strip().removesuffix(".png")
        path = db.asset_path(Path("skills") / f"{file}.png", self._assets_dir) if file else None
        if path is not None:
            pixmap = QPixmap(str(path)).scaled(side * 2, side * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pixmap.setDevicePixelRatio(2.0)
            icon.setPixmap(pixmap)
        head.addWidget(icon)
        title = QVBoxLayout()
        title.setSpacing(dp(2))
        title.addStretch(1)
        name = QLabel(str(db.skill_names.get(skill_id, "") or ""))
        name.setWordWrap(True)
        name.setStyleSheet("font-size: 12pt; font-weight: 700;")
        title.addWidget(name)
        if max_level > 1:
            maxed = level >= max_level
            text = tr("collection.skill_max") if maxed else tr("collection.skill_level", current=level, max=max_level)
            title.addWidget(QLabel(
                f"<span style='color:{c['green' if maxed else 'accent']}'>{'●' * level}</span>"
                f"<span style='color:{c['text_disabled']}'>{'●' * (max_level - level)}</span>&nbsp; "
                f"<b style='color:{c['green' if maxed else 'orange']}'>{text}</b>"))
        title.addStretch(1)
        head.addLayout(title, 1)
        description = QLabel(str(db.skill_descriptions.get(skill_id, "") or "").strip())
        description.setObjectName("dim")
        description.setTextFormat(Qt.PlainText)
        description.setWordWrap(True)
        col.addWidget(description)
        col.addStretch(1)
        upgrades = [
            f"<tr><td style='padding-right:12px; color:{c['text_dim']}'>Lv {i}</td>"
            f"<td style='color:{c['green' if i <= level else 'text_dim']}'>{line}</td></tr>"
            for i, line in enumerate(db.skill_upgrade_lines.get(skill_id) or (), start=2)
        ]
        if upgrades:
            card.setToolTip(f"<table cellspacing='0' cellpadding='1'>{''.join(upgrades)}</table>")
        return card

    @staticmethod
    def _team_memberships(unit_id: int, account: AccountData) -> List[str]:
        labels: List[str] = []
        if unit_id in account.rta_active_unit_ids():
            labels.append("RTA")
        labels += [f"Siege T{i}" for i, team in enumerate(account.siege_def_teams(), start=1) if unit_id in team]
        if unit_id in account.arena_def_team():
            labels.append("Arena Def")
        labels += [f"Arena Off T{i}" for i, deck in enumerate(account.arena_offense_decks(), start=1) if unit_id in deck]
        return labels
