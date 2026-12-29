from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from desktop_app.domain.models import AccountData, Artifact
from desktop_app.domain.artifact_effects import (
    artifact_rank_label,
    artifact_effect_text,
    ARTIFACT_MAIN_FOCUS_BY_EFFECT_ID,
)
from desktop_app.engine.efficiency import artifact_efficiency
from desktop_app.i18n import tr
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.siege_cards_widget import (
    _RUNE_QUALITY_BORDER,
    _artifact_center_slug,
    _artifact_quality_tier,
    _artifact_rich_tooltip,
    _artifact_type_icon,
)
from desktop_app.ui.widgets.card_grid import (
    ARTIFACT_TIERS,
    CardDelegate,
    CardGridView,
    CardListModel,
    draw_card_frame,
    draw_eff_bar,
    draw_text,
    draw_wearer,
    eff_colour,
    filter_bar,
    font,
)
from desktop_app.ui.widgets import chips


_ASSETS_UI = Path(__file__).resolve().parents[1] / "assets" / "ui"


def _type_text(art: Artifact) -> str:
    t = int(art.type_ or 0)
    if t == 1:
        return tr("art_opt.type_attribute")
    if t == 2:
        return tr("art_opt.type_type")
    return f"Typ {t}"


def _rank(art: Artifact) -> int:
    rank = int(getattr(art, "original_rank", 0) or 0)
    return rank if rank > 0 else int(art.rank or 0)


def _mainstat_text(art: Artifact) -> str:
    if not art.pri_effect or len(art.pri_effect) < 2:
        return ""
    eid = int(art.pri_effect[0] or 0)
    val = art.pri_effect[1]
    focus = ARTIFACT_MAIN_FOCUS_BY_EFFECT_ID.get(eid)
    if focus:
        try:
            v = float(val)
            val_str = str(int(v)) if abs(v - int(v)) < 1e-9 else f"{v:.1f}"
            return f"{focus} +{val_str}"
        except Exception:
            return f"{focus} +{val}"
    return artifact_effect_text(eid, val)


@dataclass
class _ArtRow:
    art: Artifact
    eff: float
    title: str              # "Attribut · Feuer"
    quality: str
    quality_colour: QColor
    icon: QIcon
    main: str
    subs: List[Tuple[str, int, bool]] = field(default_factory=list)  # (text, rolls, swapped)
    monster_uid: int = 0
    monster: str = ""
    change: Optional[float] = None  # efficiency gained over the item it replaces
    search: str = ""


# (i18n key of the sort entry, key function, descending)
_SORTS: List[Tuple[str, Callable[[_ArtRow], object], bool]] = [
    ("art_opt.col.efficiency", lambda r: r.eff, True),
    ("art_opt.col.quality", lambda r: (_rank(r.art), r.eff), True),
    ("art_opt.col.level", lambda r: (int(r.art.level or 0), r.eff), True),
    ("art_opt.col.type", lambda r: (int(r.art.type_ or 0), -r.eff), False),
]


def _build_row(art: Artifact, monster_name: str) -> _ArtRow:
    subs: List[Tuple[str, int, bool]] = []
    for sec in (art.sec_effects or []):
        if not sec or len(sec) < 2:
            continue
        rolls = int(sec[2] or 0) if len(sec) > 2 else 0
        swapped = bool(int(sec[3] or 0)) if len(sec) > 3 else False
        subs.append((artifact_effect_text(int(sec[0] or 0), sec[1]), rolls, swapped))
    slug = _artifact_center_slug(art)
    center = tr(f"art_opt.center.{slug}") if slug else ""
    rank = _rank(art)
    row = _ArtRow(
        art=art,
        eff=float(artifact_efficiency(art)),
        title=" · ".join(x for x in (_type_text(art), center) if x),
        quality=artifact_rank_label(rank),
        quality_colour=QColor(_RUNE_QUALITY_BORDER.get(rank, "#555555")),
        icon=_artifact_type_icon(int(art.type_ or 0), _artifact_quality_tier(art), art),
        main=_mainstat_text(art),
        subs=subs,
        monster_uid=int(art.occupied_id or 0),
        monster=monster_name,
    )
    row.search = " ".join([row.title, row.quality, row.main, monster_name] + [s[0] for s in subs]).lower()
    return row


def _row_tooltip(row: _ArtRow) -> str:
    return _artifact_rich_tooltip(row.art, f"{tr('art_opt.col.efficiency')}: <b>{row.eff:.2f}%</b>")


class _ArtifactCardDelegate(CardDelegate):
    def __init__(self, view: CardGridView, monster_icon_fn):
        super().__init__(view)
        self._monster_icon_fn = monster_icon_fn

    def paint_card(self, p: QPainter, rect, row: _ArtRow, hovered: bool, base: QFont) -> None:
        c = _theme.C
        text = QColor(c["text"])
        r = draw_card_frame(p, rect, row.quality_colour, hovered)
        x, y, w = r.left(), r.top(), r.width()

        badge = dp(52)
        row.icon.paint(p, QRectF(x - dp(4), y - dp(4), badge + dp(8), badge + dp(8)).toRect())
        tx = x + badge + dp(10)
        right_w = dp(48)
        draw_text(p, QRectF(tx, y, w - badge - dp(10) - right_w, badge / 2), row.title, font(base, 1.5, True), text)
        draw_text(p, QRectF(tx, y + badge / 2, w - badge - dp(10) - right_w, badge / 2), row.quality,
                  font(base, -0.5), row.quality_colour)
        draw_text(p, QRectF(r.right() - right_w, y, right_w, badge / 2), f"+{int(row.art.level or 0)}",
                  font(base, 1.5, True), text, Qt.AlignRight | Qt.AlignVCenter)

        y += badge + dp(8)
        line_h = dp(22)
        draw_text(p, QRectF(x, y, w, line_h), row.main, font(base, 2.0, True), text)
        y += line_h + dp(4)
        p.setPen(QPen(QColor(c["card_border"]), 1))
        p.drawLine(int(x), int(y), int(r.right()), int(y))
        y += dp(5)

        # substats with their upgrade rolls as pips on the right
        sub_h = dp(19)
        pip, pip_gap = dp(6), dp(4)
        pips_w = 4 * (pip + pip_gap)
        teal, accent = QColor("#1abc9c"), QColor(c["accent"])
        for sub_text, rolls, swapped in row.subs[:4]:
            draw_text(p, QRectF(x, y, w - pips_w - dp(6), sub_h), "• " + sub_text, font(base, 0.0), teal if swapped else text)
            p.setPen(Qt.NoPen)
            for i in range(min(rolls, 4)):
                px = r.right() - (4 - i) * (pip + pip_gap) + pip_gap
                p.setBrush(accent)
                p.drawEllipse(QRectF(px, y + (sub_h - pip) / 2, pip, pip))
            y += sub_h

        bar_h = dp(6)
        foot_h = dp(36)
        fy = r.bottom() - bar_h - dp(6) - foot_h
        eff_w = dp(76)
        draw_wearer(p, QRectF(x, fy, w - eff_w, foot_h), base, row.monster, row.change,
                    self._monster_icon_fn(row.monster_uid) if row.monster_uid and self._monster_icon_fn else None)
        draw_text(p, QRectF(r.right() - eff_w, fy, eff_w, foot_h), f"{row.eff:.1f}%", font(base, 3.0, True),
                  eff_colour(row.eff, ARTIFACT_TIERS), Qt.AlignRight | Qt.AlignVCenter)
        draw_eff_bar(p, QRectF(x, r.bottom() - bar_h, w, bar_h), row.eff, tiers=ARTIFACT_TIERS)


_ELEMENTS = ("fire", "water", "wind", "light", "dark")
_ARCHETYPES = ("attack", "defense", "hp", "support")
_QUALITIES = (5, 4, 3)


def _main_focus(art: Artifact) -> str:
    return ARTIFACT_MAIN_FOCUS_BY_EFFECT_ID.get(int(art.pri_effect[0] or 0), "") if art.pri_effect else ""


class ArtifactOptimizationWidget(QWidget):
    def __init__(
        self,
        parent: Optional[QWidget] = None,
        monster_name_fn: Callable[[int], str] | None = None,
        monster_icon_fn: Callable[[int], QIcon] | None = None,
    ):
        super().__init__(parent)
        self._account: Optional[AccountData] = None
        self._monster_name_fn = monster_name_fn
        self._search_text: str = ""
        self._rows: List[_ArtRow] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(dp(8), dp(8), dp(8), dp(8))
        layout.setSpacing(dp(8))

        self._search_box = QLineEdit()
        self._search_box.textChanged.connect(self._on_search_changed)
        filter_frame, search_row, fb = filter_bar(self._search_box)

        self.lbl_sort = QLabel("")
        search_row.addWidget(self.lbl_sort)
        self.combo_sort = QComboBox()
        self.combo_sort.setMinimumWidth(dp(140))
        self.combo_sort.currentIndexChanged.connect(self.refresh)
        search_row.addWidget(self.combo_sort)
        search_row.addStretch(1)
        self.lbl_info = QLabel("")
        search_row.addWidget(self.lbl_info)
        self.btn_reset_filters = chips.chip(search_row, on_toggle=self._on_reset_filters, checkable=False)
        policy = self.btn_reset_filters.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.btn_reset_filters.setSizePolicy(policy)

        flow = chips.FlowLayout(spacing=dp(6))
        fb.addLayout(flow, 1)
        self._type_chips = {t: chips.chip(flow, "", self.refresh) for t in (1, 2)}
        chips.divider(flow)
        self._center_chips = {}
        for slug in _ELEMENTS + _ARCHETYPES:
            if slug == "attack":
                chips.divider(flow)
            self._center_chips[slug] = chips.chip(flow, "", self.refresh, icon=_center_icon(slug))
        chips.divider(flow)
        self._main_chips = {k: chips.chip(flow, k, self.refresh) for k in ("HP", "ATK", "DEF")}
        chips.divider(flow)
        self._quality_chips = {q: chips.chip(flow, artifact_rank_label(q), self.refresh) for q in _QUALITIES}
        chips.divider(flow)
        self._inventory_chip = chips.chip(flow, "", self.refresh)
        layout.addWidget(filter_frame)

        self.view = CardGridView(min_card_width=dp(380), card_height=dp(248))
        self.model = CardListModel(_row_tooltip, self.view)
        self.view.setModel(self.model)
        self.view.setItemDelegate(_ArtifactCardDelegate(self.view, monster_icon_fn))
        layout.addWidget(self.view, 1)

        self.retranslate()

    def retranslate(self) -> None:
        self.lbl_sort.setText(tr("rune_opt.sort_label"))
        self.btn_reset_filters.setText(tr("art_opt.filter_reset"))
        self._type_chips[1].setText(tr("art_opt.type_attribute"))
        self._type_chips[2].setText(tr("art_opt.type_type"))
        for slug, btn in self._center_chips.items():
            btn.setText(tr(f"art_opt.center.{slug}"))
        self._inventory_chip.setText(tr("rune_opt.filter_inventory"))
        self._search_box.setPlaceholderText(tr("art_opt.search_placeholder"))
        current_sort = max(0, self.combo_sort.currentIndex())
        self.combo_sort.blockSignals(True)
        self.combo_sort.clear()
        for key, _fn, _desc in _SORTS:
            self.combo_sort.addItem(tr(key))
        self.combo_sort.setCurrentIndex(current_sort)
        self.combo_sort.blockSignals(False)
        self.set_account(self._account)  # rows hold translated texts

    def set_account(self, account: Optional[AccountData]) -> None:
        self._account = account
        name_fn = self._monster_name_fn or (lambda _uid: "")
        self._rows = [
            _build_row(a, name_fn(int(a.occupied_id or 0)) if int(a.occupied_id or 0) > 0 else "")
            for a in (account.artifacts if account else [])
        ]
        # hide chips nobody could match
        centers = {_artifact_center_slug(r.art) for r in self._rows}
        for slug, btn in self._center_chips.items():
            btn.setHidden(bool(self._rows) and slug not in centers)
        qualities = {_rank(r.art) for r in self._rows}
        for q, btn in self._quality_chips.items():
            btn.setHidden(bool(self._rows) and q not in qualities)
        self.refresh()

    def _all_chips(self) -> List[QPushButton]:
        return [*self._type_chips.values(), *self._center_chips.values(), *self._main_chips.values(),
                *self._quality_chips.values(), self._inventory_chip]

    def _on_reset_filters(self) -> None:
        chips.uncheck_all(self._all_chips())
        self._search_box.blockSignals(True)
        self._search_box.clear()
        self._search_box.blockSignals(False)
        self._search_text = ""
        self.refresh()

    def refresh(self, *_args) -> None:
        self.btn_reset_filters.setVisible(bool(self._search_text) or any(b.isChecked() for b in self._all_chips()))
        if not self._account:
            self.lbl_info.setText(tr("art_opt.hint_no_import"))
            self.model.set_rows([])
            return
        if not self._rows:
            self.lbl_info.setText(tr("art_opt.hint_no_rows"))
            self.model.set_rows([])
            return

        types = chips.checked(self._type_chips)
        centers = chips.checked(self._center_chips)
        mains = chips.checked(self._main_chips)
        qualities = chips.checked(self._quality_chips)
        inventory = self._inventory_chip.isChecked()
        needle = self._search_text
        rows = [
            r for r in self._rows
            if (not types or int(r.art.type_ or 0) in types)
            and (not centers or _artifact_center_slug(r.art) in centers)
            and (not mains or _main_focus(r.art) in mains)
            and (not qualities or _rank(r.art) in qualities)
            and (not inventory or not r.monster_uid)
            and (not needle or needle in r.search)
        ]
        _key, key_fn, descending = _SORTS[max(0, self.combo_sort.currentIndex())]
        rows.sort(key=key_fn, reverse=descending)

        if not rows:
            self.lbl_info.setText(tr("art_opt.hint_no_filter_rows"))
        else:
            self.lbl_info.setText(tr("art_opt.count_filtered", shown=len(rows), total=len(self._rows)))
        self.model.set_rows(rows)
        self.view.scrollToTop()

    def _on_search_changed(self, text: str) -> None:
        self._search_text = text.strip().lower()
        self.refresh()


def _center_icon(slug: str) -> QIcon:
    """Small element/archetype symbol (legend colour) for the filter chips."""
    path = _ASSETS_UI / f"artifact_symbol_{slug}_legend.png"
    return QIcon(str(path)) if path.exists() else QIcon()
