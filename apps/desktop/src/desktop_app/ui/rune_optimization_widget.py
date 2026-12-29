from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from desktop_app.domain.models import AccountData, Rune
from desktop_app.domain.presets import SET_NAMES, EFFECT_ID_TO_MAINSTAT_KEY
from desktop_app.engine.efficiency import SubUpgrade, rune_efficiency, rune_efficiency_max, rune_upgrade_plan
from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp
from desktop_app.ui import theme as _theme
from desktop_app.ui.siege_cards_widget import _RUNE_QUALITY_BORDER, _rune_rich_tooltip, rune_icon
from desktop_app.ui.widgets.card_grid import (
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

# (i18n key of the sort entry, key function); every sort is descending except set/slot.
_SORTS: List[Tuple[str, Callable[["_RuneRow"], object], bool]] = [
    ("rune_opt.col.current_eff", lambda r: r.eff, True),
    ("rune_opt.col.hero_max_eff", lambda r: r.hero_max, True),
    ("rune_opt.col.legend_max_eff", lambda r: r.legend_max, True),
    ("rune_opt.col.hero_potential", lambda r: r.hero_max - r.eff, True),
    ("rune_opt.col.legend_potential", lambda r: r.legend_max - r.eff, True),
    ("rune_opt.col.set", lambda r: (r.set_name, -r.eff), False),
    ("rune_opt.col.slot", lambda r: (int(r.rune.slot_no or 0), -r.eff), False),
]


# Sorting by a Hero value also shows the Hero gems/grinds on the cards; everything else shows Legend.
_HERO_SORTS = {"rune_opt.col.hero_max_eff", "rune_opt.col.hero_potential"}


def _plan_colour() -> str:
    """The one colour for "still to do": planned gems/grinds and the efficiency they lead to."""
    return _theme.C["elem_water"]


def _set_name_for(rune: Rune) -> str:
    sid = int(rune.set_id or 0)
    return str(SET_NAMES.get(sid, f"Set {sid}"))


def _quality_class_id(rune: Rune) -> int:
    origin = int(getattr(rune, "origin_class", 0) or 0)
    return origin if origin else int(rune.rune_class or 0)


def _quality_text(rune: Rune) -> str:
    cls_id = _quality_class_id(rune)
    base = _QUALITY_BASE_NAME.get(cls_id, f"{tr('ui.class_short')} {cls_id}")
    if cls_id in _ANCIENT_CLASS_IDS:
        return tr("rune_opt.quality_ancient", quality=base)
    return base


_PCT_KEYS = {"HP%", "ATK%", "DEF%", "CR", "CD", "RES", "ACC"}


def _stat_name(eff_id: int) -> str:
    key = EFFECT_ID_TO_MAINSTAT_KEY.get(int(eff_id or 0), f"Eff {int(eff_id or 0)}")
    base = key.rstrip("%")
    translated = tr("card_stat." + base)
    return translated if not translated.startswith("card_stat.") else base


def _pct_suffix(eff_id: int) -> str:
    key = EFFECT_ID_TO_MAINSTAT_KEY.get(int(eff_id or 0), "")
    return "%" if key in _PCT_KEYS else ""


def _stat_text(eff_id: int, value: int) -> str:
    return f"{_stat_name(eff_id)} +{int(value)}{_pct_suffix(eff_id)}"


def _plan_text(eff_id: int, up: SubUpgrade) -> str:
    unit = _pct_suffix(eff_id)
    steps = []
    if up.gem:
        steps.append(tr("rune_opt.plan_gem", v=f"{up.gem}{unit}"))
    if up.grind:
        steps.append(tr("rune_opt.plan_grind", v=f"{up.grind}{unit}"))
    return " · ".join(steps)


@dataclass
class _Sub:
    text: str          # "CR +12%" incl. grind
    grind: str = ""    # "(+7%)" shown in orange
    gem: bool = False
    plan: Dict[str, str] = field(default_factory=dict)  # tier -> "Gem 11% · Grind +10%", "" = nothing to do


@dataclass
class _RuneRow:
    rune: Rune
    eff: float
    hero_max: float
    legend_max: float
    set_name: str
    quality: str
    quality_colour: QColor
    main: str
    innate: str
    subs: List[_Sub] = field(default_factory=list)
    monster_uid: int = 0
    monster: str = ""
    change: Optional[float] = None  # efficiency gained over the item it replaces
    level: str = ""   # instead of the rune's own level, e.g. "+12→15"
    search: str = ""


def _build_row(rune: Rune, monster_name: str) -> _RuneRow:
    subs: List[_Sub] = []
    plans = {tier: rune_upgrade_plan(rune, tier) for tier in ("hero", "legend")}
    for i, sec in enumerate(rune.sec_eff or []):
        if not sec:
            continue
        eff_id = int(sec[0] or 0)
        base = int(sec[1] or 0) if len(sec) > 1 else 0
        gem = bool(int(sec[2] or 0)) if len(sec) > 2 else False
        grind = int(sec[3] or 0) if len(sec) > 3 else 0
        subs.append(_Sub(
            _stat_text(eff_id, base + grind), f"(+{grind}{_pct_suffix(eff_id)})" if grind else "", gem,
            {tier: _plan_text(eff_id, plan[i]) for tier, plan in plans.items()},
        ))
    main = _stat_text(int(rune.pri_eff[0] or 0), int(rune.pri_eff[1] or 0)) if rune.pri_eff else ""
    innate = ""
    if rune.prefix_eff and int(rune.prefix_eff[0] or 0):
        innate = _stat_text(int(rune.prefix_eff[0] or 0), int(rune.prefix_eff[1] or 0))
    row = _RuneRow(
        rune=rune,
        eff=float(rune_efficiency(rune)),
        hero_max=float(rune_efficiency_max(rune, "hero")),
        legend_max=float(rune_efficiency_max(rune, "legend")),
        set_name=_set_name_for(rune),
        quality=_quality_text(rune),
        quality_colour=QColor(_RUNE_QUALITY_BORDER.get(_quality_class_id(rune), "#555555")),
        main=main,
        innate=innate,
        subs=subs,
        monster_uid=int(rune.occupied_id or 0) if int(rune.occupied_type or 0) == 1 else 0,
        monster=monster_name,
    )
    row.search = " ".join([row.set_name, row.quality, main, innate, monster_name] + [s.text for s in subs]).lower()
    return row


def _plan_tooltip(row: _RuneRow, tier: str) -> str:
    steps = [
        f"<tr><td style='padding-right:12px'>{sub.text}</td><td style='color:{_plan_colour()}'>{sub.plan[tier]}</td></tr>"
        for sub in row.subs if sub.plan[tier]
    ]
    return f"<table cellspacing='0' cellpadding='1'>{''.join(steps)}</table>" if steps else ""


def _row_tooltip(row: _RuneRow) -> str:
    html = _rune_rich_tooltip(row.rune) + f"<p>{tr('rune_opt.col.current_eff')}: <b>{row.eff:.2f}%</b></p>"
    for tier, reach in (("legend", row.legend_max), ("hero", row.hero_max)):
        html += (
            f"<p style='margin-bottom:2px'>{tr(f'rune_opt.col.{tier}_max_eff')}: "
            f"<b style='color:{_plan_colour()}'>{reach:.2f}%</b> (+{max(0.0, reach - row.eff):.2f}%)</p>"
            + _plan_tooltip(row, tier)
        )
    return html


class _RuneCardDelegate(CardDelegate):
    def __init__(self, view: CardGridView, monster_icon_fn):
        super().__init__(view)
        self._monster_icon_fn = monster_icon_fn
        self.tier = "legend"  # whose gems/grinds the cards show

    def paint_card(self, p: QPainter, rect, row: _RuneRow, hovered: bool, base: QFont) -> None:
        c = _theme.C
        text, dim = QColor(c["text"]), QColor(c["text_dim"])
        r = draw_card_frame(p, rect, row.quality_colour, hovered)
        x, y, w = r.left(), r.top(), r.width()

        # header: rune in the shape of its slot, set + quality, level + slot
        badge = dp(50)
        side = dp(64)  # the stone reaches a little over the header's height
        shift = (badge - side) / 2
        p.drawPixmap(QRectF(x + shift, y + shift, side, side).toRect(), rune_icon(row.rune).pixmap(side * 2, side * 2))
        tx = x + badge + dp(10)
        right_w = dp(84 if row.level else 64)
        draw_text(p, QRectF(tx, y, w - badge - dp(10) - right_w, badge / 2), row.set_name, font(base, 1.5, True), text)
        draw_text(p, QRectF(tx, y + badge / 2, w - badge - dp(10) - right_w, badge / 2), row.quality,
                  font(base, -0.5), row.quality_colour)
        draw_text(p, QRectF(r.right() - right_w, y, right_w, badge / 2), row.level or f"+{int(row.rune.upgrade_curr or 0)}",
                  font(base, 1.5, True), QColor(c["orange"]) if row.level else text, Qt.AlignRight | Qt.AlignVCenter)
        draw_text(p, QRectF(r.right() - right_w, y + badge / 2, right_w, badge / 2),
                  f"{tr('ui.slot')} {int(row.rune.slot_no or 0)}", font(base, -0.5), dim, Qt.AlignRight | Qt.AlignVCenter)

        # main stat (+ innate)
        y += badge + dp(8)
        line_h = dp(22)
        main_w = draw_text(p, QRectF(x, y, w, line_h), row.main, font(base, 2.0, True), text)
        if row.innate:
            draw_text(p, QRectF(x + main_w + dp(12), y, w - main_w - dp(12), line_h), row.innate, font(base, -0.5), dim,
                      Qt.AlignRight | Qt.AlignVCenter)
        y += line_h + dp(4)
        p.setPen(QPen(QColor(c["card_border"]), 1))
        p.drawLine(int(x), int(y), int(r.right()), int(y))
        y += dp(5)

        # substats: gems in teal, grinds as orange suffix; on the right what is missing for the max
        sub_h = dp(19)
        teal, orange, planned = QColor("#1abc9c"), QColor(c["orange"]), QColor(_plan_colour())
        sub_font = font(base, 0.0)
        for sub in row.subs[:4]:
            colour = teal if sub.gem else text
            sw = draw_text(p, QRectF(x, y, w, sub_h), ("◆ " if sub.gem else "• ") + sub.text, sub_font, colour)
            if sub.grind:
                sw += dp(5) + draw_text(p, QRectF(x + sw + dp(5), y, w - sw - dp(5), sub_h), sub.grind,
                                        font(base, -0.5), orange)
            draw_text(p, QRectF(x + sw + dp(6), y, w - sw - dp(6), sub_h), sub.plan[self.tier], font(base, -0.5),
                      planned, Qt.AlignRight | Qt.AlignVCenter)
            y += sub_h

        # footer: wearer + efficiency, bar with the reachable max
        bar_h = dp(6)
        foot_h = dp(36)
        fy = r.bottom() - bar_h - dp(6) - foot_h
        eff_w = dp(76)
        draw_wearer(p, QRectF(x, fy, w - eff_w, foot_h), base, row.monster, row.change,
                    self._monster_icon_fn(row.monster_uid) if row.monster_uid and self._monster_icon_fn else None)
        draw_text(p, QRectF(r.right() - eff_w, fy, eff_w, foot_h), f"{row.eff:.1f}%", font(base, 3.0, True),
                  eff_colour(row.eff), Qt.AlignRight | Qt.AlignVCenter)
        hero = self.tier == "hero"
        reach = row.hero_max if hero else row.legend_max
        max_w = dp(118 if hero else 88)
        draw_eff_bar(p, QRectF(x, r.bottom() - bar_h, w - max_w - dp(8), bar_h), row.eff, reach)
        draw_text(p, QRectF(r.right() - max_w, r.bottom() - dp(14), max_w, dp(14)),
                  tr("rune_opt.card_max_hero" if hero else "rune_opt.card_max", v=f"{reach:.1f}"), font(base, -1.0),
                  planned if reach > row.eff else dim, Qt.AlignRight | Qt.AlignVCenter)


_MAIN_CHIPS = ("SPD", "HP%", "ATK%", "DEF%", "CR", "CD", "RES", "ACC")
_QUALITY_CHIPS = ("Legend", "Hero", "Rare", "Magic", "Normal")


class RuneOptimizationWidget(QWidget):
    def __init__(
        self,
        parent: Optional[QWidget] = None,
        rune_set_icon_fn: Callable[[int], QIcon] | None = None,
        monster_name_fn: Callable[[int], str] | None = None,
        monster_icon_fn: Callable[[int], QIcon] | None = None,
    ):
        super().__init__(parent)
        self._account: Optional[AccountData] = None
        self._rune_set_icon_fn = rune_set_icon_fn
        self._monster_name_fn = monster_name_fn
        self._search_text: str = ""
        self._rows: List[_RuneRow] = []  # all +12 runes, built once per account

        layout = QVBoxLayout(self)
        layout.setContentsMargins(dp(8), dp(8), dp(8), dp(8))
        layout.setSpacing(dp(8))

        self._search_box = QLineEdit()
        self._search_box.textChanged.connect(self._on_search_changed)
        filter_frame, search_row, fb = filter_bar(self._search_box)

        self.lbl_sort = QLabel("")
        search_row.addWidget(self.lbl_sort)
        self.combo_sort = QComboBox()
        self.combo_sort.setMinimumWidth(dp(160))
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
        fb = flow
        self.lbl_slot = QLabel("")
        fb.addWidget(self.lbl_slot)
        self._slot_chips = {n: chips.chip(fb, str(n), self.refresh) for n in range(1, 7)}
        chips.divider(fb)
        self._quality_chips = {q: chips.chip(fb, q, self.refresh) for q in _QUALITY_CHIPS}
        self._ancient_chip = chips.chip(fb, "Ancient", self.refresh)
        chips.divider(fb)
        self._main_chips = {k: chips.chip(fb, _main_label(k), self.refresh) for k in _MAIN_CHIPS}
        chips.divider(fb)
        self._inventory_chip = chips.chip(fb, "", self.refresh)

        # set icons get their own row: there are ~20 of them
        self._set_row = chips.FlowLayout(spacing=dp(6))
        filter_frame.layout().addLayout(self._set_row)
        self._set_chips: dict[int, QPushButton] = {}

        layout.addWidget(filter_frame)

        self.view = CardGridView(min_card_width=dp(300), card_height=dp(244))
        self.model = CardListModel(_row_tooltip, self.view)
        self.view.setModel(self.model)
        self._delegate = _RuneCardDelegate(self.view, monster_icon_fn)
        self.view.setItemDelegate(self._delegate)
        layout.addWidget(self.view, 1)

        self.retranslate()

    def retranslate(self) -> None:
        self.lbl_sort.setText(tr("rune_opt.sort_label"))
        self.lbl_slot.setText(tr("ui.slot"))
        self._inventory_chip.setText(tr("rune_opt.filter_inventory"))
        self.btn_reset_filters.setText(tr("rune_opt.filter_reset"))
        self._search_box.setPlaceholderText(tr("rune_opt.search_placeholder"))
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
        runes = [r for r in (account.runes if account else []) if int(r.upgrade_curr or 0) >= 12]
        name_fn = self._monster_name_fn or (lambda _uid: "")
        self._rows = [
            _build_row(r, name_fn(int(r.occupied_id or 0)) if int(r.occupied_type or 0) == 1 else "")
            for r in runes
        ]
        self._populate_filters()
        self.refresh()

    def _populate_filters(self) -> None:
        """Set chips for the sets present (icon + count); hide quality/main chips nobody has."""
        kept = chips.checked(self._set_chips)
        while self._set_row.count():
            item = self._set_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._set_chips = {}
        counts: dict[int, int] = {}
        for r in self._rows:
            sid = int(r.rune.set_id or 0)
            if sid > 0:
                counts[sid] = counts.get(sid, 0) + 1
        for sid in sorted(counts, key=lambda s: (-counts[s], str(SET_NAMES.get(s, s)))):  # most-used sets first
            icon = self._rune_set_icon_fn(sid) if self._rune_set_icon_fn else QIcon()
            btn = chips.chip(self._set_row, str(counts[sid]), icon=icon)
            btn.setIconSize(QSize(dp(22), dp(22)))
            btn.setToolTip(str(SET_NAMES.get(sid, f"Set {sid}")))
            btn.setChecked(sid in kept)
            btn.toggled.connect(self.refresh)
            self._set_chips[sid] = btn

        qualities = {_QUALITY_BASE_NAME.get(_quality_class_id(r.rune), "") for r in self._rows}
        for q, btn in self._quality_chips.items():
            btn.setHidden(bool(self._rows) and q not in qualities)
        mains = {_main_key(r.rune) for r in self._rows}
        for k, btn in self._main_chips.items():
            btn.setHidden(bool(self._rows) and k not in mains)

    def _all_chips(self) -> List[QPushButton]:
        return [*self._set_chips.values(), *self._slot_chips.values(), *self._quality_chips.values(),
                *self._main_chips.values(), self._ancient_chip, self._inventory_chip]

    def _on_reset_filters(self) -> None:
        chips.uncheck_all(self._all_chips())
        self._search_box.blockSignals(True)
        self._search_box.clear()
        self._search_box.blockSignals(False)
        self._search_text = ""
        self.refresh()

    def refresh(self, *_args) -> None:
        active = bool(self._search_text) or any(b.isChecked() for b in self._all_chips())
        self.btn_reset_filters.setVisible(active)
        if not self._account:
            self.lbl_info.setText(tr("rune_opt.hint_no_import"))
            self.model.set_rows([])
            return
        if not self._rows:
            self.lbl_info.setText(tr("rune_opt.hint_no_rows"))
            self.model.set_rows([])
            return

        sets = chips.checked(self._set_chips)
        slots = chips.checked(self._slot_chips)
        qualities = chips.checked(self._quality_chips)
        mains = chips.checked(self._main_chips)
        ancient = self._ancient_chip.isChecked()
        inventory = self._inventory_chip.isChecked()
        needle = self._search_text
        rows = [
            r for r in self._rows
            if (not sets or int(r.rune.set_id or 0) in sets)
            and (not slots or int(r.rune.slot_no or 0) in slots)
            and (not qualities or _QUALITY_BASE_NAME.get(_quality_class_id(r.rune), "") in qualities)
            and (not ancient or _quality_class_id(r.rune) in _ANCIENT_CLASS_IDS)
            and (not mains or _main_key(r.rune) in mains)
            and (not inventory or not r.monster_uid)
            and (not needle or needle in r.search)
        ]
        sort_key, key_fn, descending = _SORTS[max(0, self.combo_sort.currentIndex())]
        self._delegate.tier = "hero" if sort_key in _HERO_SORTS else "legend"
        rows.sort(key=key_fn, reverse=descending)

        if rows:
            self.lbl_info.setText(tr("rune_opt.count_filtered", shown=len(rows), total=len(self._rows)))
        else:
            self.lbl_info.setText(tr("rune_opt.hint_no_filter_rows"))
        self.model.set_rows(rows)
        self.view.scrollToTop()

    def _on_search_changed(self, text: str) -> None:
        self._search_text = text.strip().lower()
        self.refresh()


def _main_key(rune: Rune) -> str:
    return EFFECT_ID_TO_MAINSTAT_KEY.get(int(rune.pri_eff[0] or 0), "") if rune.pri_eff else ""


def _main_label(key: str) -> str:
    if key.endswith("%"):
        return key
    translated = tr("card_stat." + key)
    return key if translated.startswith("card_stat.") else translated
