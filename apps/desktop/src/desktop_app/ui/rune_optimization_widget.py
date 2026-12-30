from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from desktop_app.domain.models import AccountData, Rune
from desktop_app.domain.presets import SET_NAMES, EFFECT_ID_TO_MAINSTAT_KEY
from desktop_app.engine.efficiency import (
    RuneCheck, StockPlan, SubUpgrade, rune_checks, rune_efficiency, rune_efficiency_max, rune_upgrade_plan, stock_plans, worn_runes,
)
from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp
from desktop_app.ui import theme as _theme
from desktop_app.ui.siege_cards_widget import _RUNE_QUALITY_BORDER, _rune_rich_tooltip, pixmap_html, rune_icon, slot_icon
from desktop_app.ui.widgets.card_grid import (
    CardDelegate,
    CardGridView,
    CardListModel,
    SortEntry,
    direction_button,
    draw_card_frame,
    draw_eff_bar,
    draw_portrait,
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

_SORTS: List[SortEntry] = [
    ("rune_opt.col.current_eff", lambda r: r.eff, True),
    ("rune_opt.col.hero_max_eff", lambda r: r.hero_max, True),
    ("rune_opt.col.legend_max_eff", lambda r: r.legend_max, True),
    ("rune_opt.col.hero_potential", lambda r: r.hero_max - r.eff, True),
    ("rune_opt.col.legend_potential", lambda r: r.legend_max - r.eff, True),
    ("rune_opt.col.stock_potential", lambda r: max(0.0, r.stock_max - r.eff), True),
    ("rune_opt.col.set", lambda r: r.set_name, False),
    ("rune_opt.col.slot", lambda r: int(r.rune.slot_no or 0), False),
]


# Sorting by a Hero value also shows the Hero gems/grinds on the cards; everything else shows Legend.
_HERO_SORTS = {"rune_opt.col.hero_max_eff", "rune_opt.col.hero_potential"}

# What to do with a rune below +12 -> its colour, in the order the cards are shown
_VERDICTS = {"raise": "green", "test": "orange", "sell": "red", "keep": "text_dim"}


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


def _plan_text(eff_id: int, up: SubUpgrade, stones: List[str] | None = None) -> str:
    """*stones*: names of the stones to use, taken off the list."""
    unit = _pct_suffix(up.stat or eff_id)
    steps = []
    if up.gem:
        steps.append(tr("rune_opt.plan_gem", v=f"{_stat_name(up.stat)} {up.gem}{unit}" if up.stat else f"{up.gem}{unit}"))
    if up.grind:
        steps.append(tr("rune_opt.plan_grind", v=f"{up.grind}{unit}"))
    return " · ".join(f"{step} ({stones.pop(0)})" if stones else step for step in steps)


@dataclass
class _Sub:
    text: str          # "CR +12%" incl. grind
    grind: str = ""    # "(+7%)" shown in orange
    gem: bool = False
    # "hero", "legend" or "stock" (what the stones in stock allow) -> "Gem 11% · Grind +10%", "" = nothing to do
    plan: Dict[str, str] = field(default_factory=dict)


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
    stock_max: float = 0.0  # efficiency with the stones in stock, 0 = nothing to do
    check: Optional[RuneCheck] = None  # only for runes below +12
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


def _add_stock_plan(row: _RuneRow, plan: StockPlan) -> None:
    stones = [
        ("Immemorial " if stone_id // 10000 == 99 else "") + ("Legend" if stone_id % 10 == 5 else "Hero") for _type, stone_id in plan.stones
    ]
    steps = [(int(sec[0] or 0), up) for sec, up in zip(row.rune.sec_eff, plan.subs) if sec]
    for sub, (eff_id, up) in zip(row.subs, steps):
        sub.plan["stock"], sub.plan["stock_tip"] = _plan_text(eff_id, up), _plan_text(eff_id, up, stones)
    row.stock_max = plan.efficiency


def _plan_tooltip(row: _RuneRow, tier: str) -> str:
    steps = [
        f"<tr><td style='padding-right:12px'>{sub.text}</td><td style='color:{plan_colour()}'>{sub.plan[tier]}</td></tr>"
        for sub in row.subs if sub.plan.get(tier)
    ]
    return f"<table cellspacing='0' cellpadding='1'>{''.join(steps)}</table>" if steps else ""


def _row_tooltip(row: _RuneRow) -> str:
    html = _rune_rich_tooltip(row.rune) + f"<p>{tr('rune_opt.col.current_eff')}: <b>{row.eff:.2f}%</b></p>"
    if row.check:  # nobody wears one like it, and the card itself says the rest
        return html
    reachable = [("rune_opt.col.stock_max_eff", "stock_tip", row.stock_max)] if row.stock_max else []
    reachable += [("rune_opt.col.legend_max_eff", "legend", row.legend_max), ("rune_opt.col.hero_max_eff", "hero", row.hero_max)]
    for label, tier, reach in reachable:
        html += (
            f"<p style='margin-bottom:2px'>{tr(label)}: "
            f"<b style='color:{plan_colour()}'>{reach:.2f}%</b> (+{max(0.0, reach - row.eff):.2f}%)</p>"
            + _plan_tooltip(row, tier)
        )
    return html


def _content_name(mode: str) -> str:
    """Where a monster wears a rune it does not always wear; the game's names are the same in every language."""
    kind = mode.removeprefix("deck_").split("_")[0]
    return {"": "", "rta": "RTA", "siege": "Siege", "22": "Siege", "arena": "Arena", "1": "Arena"}.get(kind, "Deck")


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
        teal, orange, planned = QColor("#1abc9c"), QColor(c["orange"]), QColor(plan_colour())
        sub_font = font(base, 0.0)
        for sub in row.subs[:4]:
            colour = teal if sub.gem else text
            sw = draw_text(p, QRectF(x, y, w, sub_h), ("◆ " if sub.gem else "• ") + sub.text, sub_font, colour)
            if sub.grind:
                sw += dp(5) + draw_text(p, QRectF(x + sw + dp(5), y, w - sw - dp(5), sub_h), sub.grind,
                                        font(base, -0.5), orange)
            draw_text(p, QRectF(x + sw + dp(6), y, w - sw - dp(6), sub_h), "" if row.check else sub.plan.get(self.tier, ""), font(base, -0.5),
                      planned, Qt.AlignRight | Qt.AlignVCenter)
            y += sub_h

        # footer: wearer + efficiency, bar with the reachable max
        bar_h = dp(6)
        foot_h = dp(36)
        fy = r.bottom() - bar_h - dp(6) - foot_h
        eff_w = dp(76)
        icon = self._monster_icon_fn(row.monster_uid) if row.monster_uid and self._monster_icon_fn else None
        if row.check:
            self._paint_check(p, QRectF(x, fy, w - eff_w, foot_h), row.check, icon, base)
        else:
            draw_wearer(p, QRectF(x, fy, w - eff_w, foot_h), base, row.monster, row.change, icon)
        draw_text(p, QRectF(r.right() - eff_w, fy, eff_w, foot_h), f"{row.eff:.1f}%", font(base, 3.0, True),
                  eff_colour(row.eff), Qt.AlignRight | Qt.AlignVCenter)
        reach, label, max_w = {
            "hero": (row.hero_max, "rune_opt.card_max_hero", dp(130)),
            "stock": (row.stock_max, "rune_opt.card_max_stock", dp(130)),
        }.get("hero" if row.check else self.tier, (row.legend_max, "rune_opt.card_max", dp(88)))
        draw_eff_bar(p, QRectF(x, r.bottom() - bar_h, w - max_w - dp(8), bar_h), row.eff, reach)
        draw_text(p, QRectF(r.right() - max_w, r.bottom() - dp(14), max_w, dp(14)),
                  tr(label, v=f"{reach:.1f}"), font(base, -1.0),
                  planned if reach > row.eff else dim, Qt.AlignRight | Qt.AlignVCenter)

    @staticmethod
    def _paint_check(p: QPainter, rect: QRectF, check: RuneCheck, icon: QIcon | None, base: QFont) -> None:
        if icon is not None:
            draw_portrait(p, QRectF(rect.left(), rect.top(), rect.height(), rect.height()), icon)
            rect = rect.adjusted(rect.height() + dp(8), 0, 0, 0)
        half = rect.height() / 2
        draw_text(p, QRectF(rect.left(), rect.top(), rect.width(), half), tr(f"rune_opt.check_{check.verdict}"), font(base, 1.0, True),
                  QColor(_theme.C[_VERDICTS[check.verdict]]))
        text = tr("rune_opt.check_line", average=f"{check.average:.0f}", weakest=f"{check.weakest:.0f}") if check.weakest else (
            tr("rune_opt.check_line_alone", average=f"{check.average:.0f}"))
        draw_text(p, QRectF(rect.left(), rect.top() + half, rect.width(), half), text, font(base, -1.0), QColor(_theme.C["text_dim"]))


_MAIN_CHIPS = ("SPD", "HP%", "ATK%", "DEF%", "CR", "CD", "RES", "ACC")
_QUALITY_CHIPS = {"Legend": 5, "Hero": 4, "Rare": 3, "Magic": 2, "Normal": 0}  # -> class whose colour the chip has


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
        self._low_rows: Optional[List[_RuneRow]] = None  # those below, checked when they are first shown
        self._stock_planned = False
        self._worn: Dict[int, tuple[int, str]] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(dp(8), dp(8), dp(8), dp(8))
        layout.setSpacing(dp(8))

        self._search_box = QLineEdit()
        self._search_box.textChanged.connect(self._on_search_changed)
        filter_frame, search_row, groups, side = filter_bar(self._search_box)

        # one view at a time: all runes from +12 on, those the stock can improve, or those below +12
        mode_flow = chips.FlowLayout(spacing=dp(6))
        search_row.insertLayout(0, mode_flow, 1)
        search_row.setStretchFactor(self._search_box, 0)
        self._search_box.setMinimumWidth(dp(235))  # shows the whole placeholder
        modes = QFrame()
        modes.setObjectName("filterModes")
        mode_row = QHBoxLayout(modes)
        mode_row.setContentsMargins(dp(3), dp(3), dp(3), dp(3))
        mode_row.setSpacing(dp(2))
        self._modes = QButtonGroup(self)
        self._all_chip, self._stock_chip, self._low_chip = (chips.chip(mode_row) for _ in range(3))
        for btn in (self._all_chip, self._stock_chip, self._low_chip):
            self._modes.addButton(btn)
        self._all_chip.setChecked(True)
        self._modes.buttonToggled.connect(lambda _btn, on: on and self.refresh())
        mode_flow.addWidget(modes)
        self._verdict_chips = {v: chips.chip(mode_flow, "", self.refresh, chips.dot_icon(QColor(_theme.C[c]))) for v, c in _VERDICTS.items()}
        for btn in self._verdict_chips.values():
            btn.setIconSize(QSize(dp(10), dp(10)))

        self.combo_sort = QComboBox()
        self.combo_sort.setMinimumWidth(dp(160))
        self.combo_sort.currentIndexChanged.connect(self.refresh)
        search_row.addWidget(self.combo_sort)
        self.btn_direction = direction_button(search_row, self.refresh)

        self.lbl_slot, row = chips.group(groups)
        self._slot_chips = {n: chips.chip(row, "", self.refresh, slot_icon(n, _theme.C["text"], _theme.C["accent"])) for n in range(1, 7)}
        for btn in self._slot_chips.values():
            btn.setFlat(True)
            btn.setIconSize(QSize(dp(32), dp(32)))
            btn.setFixedWidth(dp(40))
        self.lbl_main, row = chips.group(groups)
        self._main_chips = {k: chips.chip(row, _main_label(k), self.refresh) for k in _MAIN_CHIPS}
        self.lbl_quality, row = chips.group(groups)
        self._quality_chips = {q: chips.chip(row, q, self.refresh) for q in _QUALITY_CHIPS}
        for q, btn in self._quality_chips.items():
            chips.tint(btn, _RUNE_QUALITY_BORDER.get(_QUALITY_CHIPS[q], _theme.C["text_dim"]))
        self._ancient_chip = chips.chip(row, "Ancient", self.refresh)
        chips.tint(self._ancient_chip, _theme.C["stat_key_color"])
        self.lbl_info = QLabel("")
        side.addWidget(self.lbl_info, 0, Qt.AlignRight)
        side.addStretch(1)
        self.btn_reset_filters = reset_button(side, self._on_reset_filters)

        # the sets get their own row: there are ~20 of them
        sets = QHBoxLayout()
        filter_frame.layout().addLayout(sets)
        self.lbl_set, self._set_row = chips.group(sets, chips.FlowLayout(spacing=dp(4)))
        self._inventory_chip = ToggleSwitch()
        self._inventory_chip.toggled.connect(self.refresh)
        sets.setStretch(0, 1)
        sets.addWidget(self._inventory_chip, 0, Qt.AlignBottom)
        self._set_chips: dict[int, QPushButton] = {}

        layout.addWidget(filter_frame)

        self.view = CardGridView(min_card_width=dp(300), card_height=dp(244))
        self.model = CardListModel(self._tooltip, self.view)
        self.view.setModel(self.model)
        self._delegate = _RuneCardDelegate(self.view, monster_icon_fn)
        self.view.setItemDelegate(self._delegate)
        self._compared = _RuneCardDelegate(self.view, monster_icon_fn)
        self._compared.tier = "hero"  # like the values of a RuneCheck
        layout.addWidget(self.view, 1)

        self.retranslate()

    def retranslate(self) -> None:
        self.combo_sort.setToolTip(tr("rune_opt.sort_label"))
        for caption, key in ((self.lbl_slot, "ui.slot"), (self.lbl_main, "ui.main_stat"), (self.lbl_quality, "art_opt.col.quality"),
                             (self.lbl_set, "rune_opt.col.set")):
            caption.setText(tr(key).upper())
        for n, btn in self._slot_chips.items():
            btn.setToolTip(f"{tr('ui.slot')} {n}")
            btn.setAccessibleName(btn.toolTip())
        self._all_chip.setText(tr("rune_opt.filter_all"))
        self._inventory_chip.setText(tr("rune_opt.filter_inventory"))
        self._stock_chip.setText(tr("rune_opt.filter_stock"))
        self._stock_chip.setToolTip(tr("rune_opt.filter_stock_tip"))
        self._low_chip.setText(tr("rune_opt.filter_low"))
        self._low_chip.setToolTip(tr("rune_opt.filter_low_tip"))
        for verdict, btn in self._verdict_chips.items():
            btn.setToolTip(tr(f"rune_opt.check_{verdict}_tip"))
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
        self._rows = self._build_rows([r for r in (account.runes if account else []) if int(r.upgrade_curr or 0) >= 12])
        self._low_rows, self._stock_planned = None, False
        self._worn = worn_runes(account) if account else {}
        self._stock_chip.setHidden(not (account and account.rune_stones))
        if self._stock_chip.isHidden() and self._stock_chip.isChecked():
            self._all_chip.setChecked(True)
        self._populate_filters()
        self.refresh()

    def _build_rows(self, runes: List[Rune]) -> List[_RuneRow]:
        name_fn = self._monster_name_fn or (lambda _uid: "")
        return [_build_row(r, name_fn(int(r.occupied_id or 0)) if int(r.occupied_type or 0) == 1 else "") for r in runes]

    def _tooltip(self, row: _RuneRow) -> str:
        """A rune below +12 beside the worn one it is measured by, everything else as text."""
        rival = row.check.rival if row.check else None
        if rival is None:
            return _row_tooltip(row)
        uid, mode = self._worn[int(rival.rune_id)]
        name = self._monster_name_fn(uid) if self._monster_name_fn else ""
        worn = _build_row(rival, " · ".join(filter(None, (name, _content_name(mode)))))
        worn.monster_uid, worn.hero_max = uid, row.check.weakest
        card = QRect(0, 0, dp(320), self.view.card_size().height())
        size, ratio = QSize(2 * card.width() + dp(12), card.height()), self.devicePixelRatioF()
        both = QPixmap(size * ratio)
        both.setDevicePixelRatio(ratio)
        both.fill(Qt.transparent)
        painter = QPainter(both)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self._compared.paint_card(painter, card, row, False, self.view.font())
        self._compared.paint_card(painter, card.translated(size.width() - card.width(), 0), worn, False, self.view.font())
        painter.end()
        return pixmap_html(both, size.width(), size.height())

    def _checked_low_rows(self) -> List[_RuneRow]:
        if self._low_rows is None:
            found = rune_checks(self._account)
            self._low_rows = self._build_rows([r for r in self._account.runes if int(r.rune_id) in found])
            for row in self._low_rows:
                row.check = found[int(row.rune.rune_id)]
                row.hero_max = row.legend_max = row.check.best
        return self._low_rows

    def _plan_stock(self) -> None:
        if not self._stock_planned:
            plans = stock_plans(self._account)
            for row in self._rows:
                if int(row.rune.rune_id) in plans:
                    _add_stock_plan(row, plans[int(row.rune.rune_id)])
            self._stock_planned = True

    def _populate_filters(self) -> None:
        """Set chips for the sets present; hide quality/main chips nobody has."""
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
            btn = chips.chip(self._set_row, icon=icon)
            chips.icon_chip(btn, f"{SET_NAMES.get(sid, f'Set {sid}')} · {counts[sid]}")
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
                *self._main_chips.values(), self._ancient_chip, self._inventory_chip, *self._verdict_chips.values()]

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
        low = self._low_chip.isChecked() and self._account is not None
        for btn in self._verdict_chips.values():
            btn.setVisible(low)
        if not self._account:
            self.lbl_info.setText(tr("rune_opt.hint_no_import"))
            self.model.set_rows([])
            return
        all_rows = self._checked_low_rows() if low else self._rows
        if not all_rows:
            self.lbl_info.setText(tr("rune_opt.hint_no_low_rows" if low else "rune_opt.hint_no_rows"))
            self.model.set_rows([])
            return

        sets = chips.checked(self._set_chips)
        slots = chips.checked(self._slot_chips)
        qualities = chips.checked(self._quality_chips)
        mains = chips.checked(self._main_chips)
        ancient = self._ancient_chip.isChecked()
        inventory = self._inventory_chip.isChecked()
        verdicts = chips.checked(self._verdict_chips) if low else set()
        stock = self._stock_chip.isChecked()
        if stock:
            self._plan_stock()
        for verdict, btn in self._verdict_chips.items() if low else ():
            btn.setText(f"{tr(f'rune_opt.check_{verdict}')} {sum(r.check.verdict == verdict for r in all_rows)}")
        needle = self._search_text
        rows = [
            r for r in all_rows
            if (not sets or int(r.rune.set_id or 0) in sets)
            and (not slots or int(r.rune.slot_no or 0) in slots)
            and (not qualities or _QUALITY_BASE_NAME.get(_quality_class_id(r.rune), "") in qualities)
            and (not ancient or _quality_class_id(r.rune) in _ANCIENT_CLASS_IDS)
            and (not mains or _main_key(r.rune) in mains)
            and (not inventory or not r.monster_uid)
            and (not stock or r.stock_max)
            and (not verdicts or r.check.verdict in verdicts)
            and (not needle or needle in r.search)
        ]
        sort_key = sort_rows(rows, _SORTS, self.combo_sort, self.btn_direction)
        self._delegate.tier = "stock" if stock else "hero" if sort_key in _HERO_SORTS else "legend"
        if stock:
            rows.sort(key=lambda r: int(r.rune.rune_id) not in self._worn)
        if low:
            rows.sort(key=lambda r: list(_VERDICTS).index(r.check.verdict))

        self.lbl_info.setText(tr("rune_opt.count_filtered", shown=len(rows), total=len(all_rows)))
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
