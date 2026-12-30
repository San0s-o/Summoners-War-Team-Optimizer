from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPen, QPixmap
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
from desktop_app.engine.efficiency import artifact_conversion_plan, artifact_efficiency, artifact_efficiency_max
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
    SortEntry,
    direction_button,
    draw_card_frame,
    draw_eff_bar,
    draw_text,
    draw_wearer,
    eff_colour,
    filter_bar,
    font,
    plan_colour,
    reset_button,
    sort_rows,
)
from desktop_app.ui.widgets import chips
from desktop_app.ui.widgets.def_board import ToggleSwitch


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
    subs: List[Tuple[str, int, bool]] = field(default_factory=list)  # (text, rolls, converted)
    eff_max: float = 0.0
    plan: Tuple[int, str] = (-1, "")  # which sub to convert and into what
    monster_uid: int = 0
    monster: str = ""
    change: Optional[float] = None  # efficiency gained over the item it replaces
    search: str = ""


_SORTS: List[SortEntry] = [
    ("art_opt.col.efficiency", lambda r: r.eff, True),
    ("art_opt.col.max_eff", lambda r: r.eff_max, True),
    ("art_opt.col.potential", lambda r: r.eff_max - r.eff, True),
    ("art_opt.col.quality", lambda r: _rank(r.art), True),
    ("art_opt.col.level", lambda r: int(r.art.level or 0), True),
    ("art_opt.col.type", lambda r: int(r.art.type_ or 0), False),
]


def _build_row(art: Artifact, monster_name: str) -> _ArtRow:
    subs: List[Tuple[str, int, bool]] = []
    conversion, plan = artifact_conversion_plan(art), (-1, "")
    for i, sec in enumerate(art.sec_effects or []):
        if not sec or len(sec) < 2:
            continue
        rolls = int(sec[2] or 0) if len(sec) > 2 else 0
        if conversion and conversion.index == i:
            plan = (len(subs), "→ " + artifact_effect_text(conversion.effect, conversion.value))
        subs.append((artifact_effect_text(int(sec[0] or 0), sec[1]), rolls, any(sec[3:5])))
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
        eff_max=artifact_efficiency_max(art),
        plan=plan,
        monster_uid=int(art.occupied_id or 0),
        monster=monster_name,
    )
    row.search = " ".join([row.title, row.quality, row.main, monster_name] + [s[0] for s in subs]).lower()
    return row


def _row_tooltip(row: _ArtRow) -> str:
    footer = f"{tr('art_opt.col.efficiency')}: <b>{row.eff:.2f}%</b>"
    index, text = row.plan
    if index >= 0:
        footer += (f"<br>{tr('art_opt.col.max_eff')}: <b style='color:{plan_colour()}'>{row.eff_max:.2f}%</b>"
                   f"<br>{tr('art_opt.plan_convert')}: {row.subs[index][0]} <span style='color:{plan_colour()}'>{text}</span>")
    return _artifact_rich_tooltip(row.art, footer)


CARD_HEIGHT = dp(260)  # four substats and one line for the planned conversion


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

        # substats with their upgrade rolls as pips on the right, the planned conversion below its substat
        sub_h = dp(19)
        pip, pip_gap = dp(6), dp(4)
        pips_w = 4 * (pip + pip_gap)
        teal, accent = QColor("#1abc9c"), QColor(c["accent"])
        for number, (sub_text, rolls, converted) in enumerate(row.subs[:4]):
            draw_text(p, QRectF(x, y, w - pips_w - dp(6), sub_h), ("◆ " if converted else "• ") + sub_text, font(base, 0.0),
                      teal if converted else text)
            p.setPen(Qt.NoPen)
            for i in range(min(rolls, 4)):
                px = r.right() - (4 - i) * (pip + pip_gap) + pip_gap
                p.setBrush(accent)
                p.drawEllipse(QRectF(px, y + (sub_h - pip) / 2, pip, pip))
            y += sub_h
            if number == row.plan[0]:
                draw_text(p, QRectF(x + dp(12), y, w - dp(12), sub_h), row.plan[1], font(base, -0.5), QColor(plan_colour()))
                y += sub_h

        bar_h = dp(6)
        foot_h = dp(36)
        fy = r.bottom() - bar_h - dp(6) - foot_h
        eff_w = dp(76)
        draw_wearer(p, QRectF(x, fy, w - eff_w, foot_h), base, row.monster, row.change,
                    self._monster_icon_fn(row.monster_uid) if row.monster_uid and self._monster_icon_fn else None)
        draw_text(p, QRectF(r.right() - eff_w, fy, eff_w, foot_h), f"{row.eff:.1f}%", font(base, 3.0, True),
                  eff_colour(row.eff, ARTIFACT_TIERS), Qt.AlignRight | Qt.AlignVCenter)
        max_w = dp(88) if row.plan[1] else 0
        draw_eff_bar(p, QRectF(x, r.bottom() - bar_h, w - max_w, bar_h), row.eff, row.eff_max, ARTIFACT_TIERS)
        if row.plan[1]:
            draw_text(p, QRectF(r.right() - max_w, r.bottom() - dp(14), max_w, dp(14)),
                      tr("rune_opt.card_max", v=f"{row.eff_max:.1f}"), font(base, -1.0), QColor(plan_colour()),
                      Qt.AlignRight | Qt.AlignVCenter)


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
        filter_frame, search_row, groups, side = filter_bar(self._search_box)

        self.combo_sort = QComboBox()
        self.combo_sort.setMinimumWidth(dp(140))
        self.combo_sort.currentIndexChanged.connect(self.refresh)
        search_row.addWidget(self.combo_sort)
        self.btn_direction = direction_button(search_row, self.refresh)
        search_row.addStretch(1)
        self.btn_reset_filters = reset_button(search_row, self._on_reset_filters)
        self.lbl_info = QLabel("")
        search_row.addWidget(self.lbl_info)

        self.lbl_kind, row = chips.group(groups)
        self._type_chips = {t: chips.chip(row, "", self.refresh) for t in (1, 2)}
        self.lbl_element, row = chips.group(groups)
        self._center_chips = {slug: chips.chip(row, "", self.refresh, icon=_center_icon(slug)) for slug in _ELEMENTS}
        self.lbl_type, row = chips.group(groups)
        self._center_chips |= {slug: chips.chip(row, "", self.refresh, icon=_center_icon(slug)) for slug in _ARCHETYPES}
        self.lbl_main, row = chips.group(groups)
        self._main_chips = {k: chips.chip(row, k, self.refresh) for k in ("HP", "ATK", "DEF")}
        self.lbl_quality, row = chips.group(groups)
        self._quality_chips = {q: chips.chip(row, artifact_rank_label(q), self.refresh) for q in _QUALITIES}
        for q, btn in self._quality_chips.items():
            chips.tint(btn, _RUNE_QUALITY_BORDER[q])
        self._inventory_chip = ToggleSwitch()
        self._inventory_chip.toggled.connect(self.refresh)
        side.addWidget(self._inventory_chip, 0, Qt.AlignBottom)
        layout.addWidget(filter_frame)

        self.view = CardGridView(min_card_width=dp(380), card_height=CARD_HEIGHT)
        self.model = CardListModel(_row_tooltip, self.view)
        self.view.setModel(self.model)
        self.view.setItemDelegate(_ArtifactCardDelegate(self.view, monster_icon_fn))
        layout.addWidget(self.view, 1)

        self.retranslate()

    def retranslate(self) -> None:
        self.combo_sort.setToolTip(tr("rune_opt.sort_label"))
        for caption, key in ((self.lbl_kind, "art_opt.kind"), (self.lbl_element, "art_opt.type_attribute"), (self.lbl_type, "art_opt.type_type"),
                             (self.lbl_main, "ui.main_stat"), (self.lbl_quality, "art_opt.col.quality")):
            caption.setText(tr(key).upper())
        self.btn_reset_filters.setText(tr("art_opt.filter_reset"))
        self._type_chips[1].setText(tr("art_opt.type_attribute"))
        self._type_chips[2].setText(tr("art_opt.type_type"))
        for slug, btn in self._center_chips.items():
            chips.icon_chip(btn, tr(f"art_opt.center.{slug}"))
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
        sort_rows(rows, _SORTS, self.combo_sort, self.btn_direction)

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
    """Element/archetype symbol for the filter chips: elements in their colour, all without the white edge."""
    image = QImage(str(_ASSETS_UI / f"artifact_symbol_{slug}_legend.png")).convertToFormat(QImage.Format_ARGB32)
    colour = QColor(_theme.C[f"elem_{slug}" if slug in _ELEMENTS else "text"])
    for y in range(image.height()):
        for x in range(image.width()):
            old = image.pixelColor(x, y)
            colour.setAlphaF(old.alphaF() * min(1.0, old.saturationF() * 1.5))  # the symbol is orange, its edge white
            image.setPixelColor(x, y, colour)
    return QIcon(QPixmap.fromImage(image))
