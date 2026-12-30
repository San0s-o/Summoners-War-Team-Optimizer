from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QEasingCurve, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from desktop_app.domain.models import AccountData, Unit
from desktop_app.domain.monster_db import MonsterDB, MonsterInfo
from desktop_app.domain.presets import SET_NAMES, set_progress
from desktop_app.i18n import tr
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.dialogs.monster_detail_dialog import MonsterDetailDialog
from desktop_app.ui.siege_cards_widget import _icon_for, _rune_set_icon_cached
from desktop_app.ui.widgets import chips as chip_kit
from desktop_app.ui.widgets.card_grid import filter_bar, reset_button
from desktop_app.ui.widgets.def_board import ToggleSwitch
from desktop_app.ui.widgets.close_button import _mix
from desktop_app.ui.widgets.selection_combos import _NoScrollComboBox
from desktop_app.ui.widgets.unit_slot_card import element_colour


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


_ELEMENTS = ("fire", "water", "wind", "light", "dark")
_ARCHETYPES = (("Attack", "ATK"), ("Defense", "DEF"), ("HP", "HP"), ("Support", "Support"))
_SORTS = ("nat", "name", "element", "skillups", "newest")


class _MonsterTile(QWidget):
    """Portrait, name and worn rune sets in the element colour; a click opens the info sheet."""

    W, H = 104, 144

    def __init__(self, owner: "MonsterCollectionWidget", info: MonsterInfo, unit: Unit,
                 icon: QIcon, missing: int, sets: List[int], parent: QWidget):
        super().__init__(parent)
        self._owner = owner
        self.info = info
        self.unit = unit
        self.missing = int(missing)
        self.name = str(info.name or "")
        self.element = str(info.element or "").lower()
        self._elem = element_colour(self.element)
        side = dp(self.W) - 2 * dp(8)
        self._pix = icon.pixmap(side * 2, side * 2) if not icon.isNull() else None
        self._sets = [_rune_set_icon_cached(str(owner._assets_dir), sid) for sid in sets]
        self._t = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._tick)
        self.setFixedSize(dp(self.W), dp(self.H))
        self.setCursor(Qt.PointingHandCursor)
        tip = "\n".join([self.name, *([", ".join(SET_NAMES[sid] for sid in sets)] if sets else [])])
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
        tint = QLinearGradient(r.topLeft(), r.bottomLeft())
        tint.setColorAt(0, _mix(QColor(c["card_bg"]), self._elem, 0.26 + 0.16 * t))
        tint.setColorAt(1, QColor(c["card_bg"]))
        p.setBrush(tint)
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
        name_font.setPixelSize(dp(13))
        name_font.setWeight(QFont.DemiBold)
        p.setFont(name_font)
        p.setPen(QColor(c["text"]))
        text_rect = QRectF(dp(4), port.bottom() + dp(4), self.width() - dp(8), dp(18))
        p.drawText(text_rect, Qt.AlignCenter,
                   QFontMetrics(name_font).elidedText(self.name, Qt.ElideRight, int(text_rect.width())))
        icon, gap = dp(17), dp(4)
        x = (self.width() - len(self._sets) * (icon + gap) + gap) / 2
        for sign in self._sets:
            p.drawPixmap(QRectF(x, text_rect.bottom() + dp(2), icon, icon).toRect(), sign.pixmap(icon * 2, icon * 2))
            x += icon + gap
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
    """Lays the visible tiles out in as many columns as fit, group by group; hidden tiles stay parked."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._groups: List[Tuple[Optional[QLabel], List[_MonsterTile]]] = []

    def set_groups(self, groups: List[Tuple[str, List[_MonsterTile]]]) -> None:
        """(heading as rich text or "", its tiles)"""
        for head, _tiles in self._groups:
            if head is not None:
                head.hide()
                head.deleteLater()
        self._groups = []
        for title, tiles in groups:
            head = QLabel(title, self) if title else None
            if head is not None:
                head.adjustSize()
                head.show()
            self._groups.append((head, tiles))
        self._relayout()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._relayout()

    def _relayout(self) -> None:
        gap = dp(8)
        tw, th = dp(_MonsterTile.W), dp(_MonsterTile.H)
        cols = max(1, (self.width() + gap) // (tw + gap))
        step_x = (self.width() - tw) / (cols - 1) if cols > 1 else 0  # justify columns to the full width
        y = 0
        for head, tiles in self._groups:
            if head is not None:
                head.move(dp(2), y)
                y += head.height() + gap
            for i, tile in enumerate(tiles):
                tile.move(round((i % cols) * step_x), y + (i // cols) * (th + gap))
            y += -(-len(tiles) // cols) * (th + gap) + dp(8)
        self.setMinimumHeight(y)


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

        self._search = QLineEdit()
        self._search.textChanged.connect(self._apply_filters)
        filters, top, groups, side = filter_bar(self._search)
        outer.addWidget(filters)
        self._sort = _NoScrollComboBox()
        self._sort.currentIndexChanged.connect(self._apply_filters)
        top.addWidget(self._sort)
        top.addStretch(1)
        self._reset_btn = reset_button(top, self._reset_filters)
        self._count_label = QLabel("")
        top.addWidget(self._count_label)

        self._lbl_element, chips = chip_kit.group(groups)
        self._elem_chips: Dict[str, QPushButton] = {}
        for elem in _ELEMENTS:
            self._elem_chips[elem] = chip_kit.chip(chips, "", self._apply_filters, chip_kit.dot_icon(element_colour(elem), dp(10)))
            self._elem_chips[elem].setIconSize(QSize(dp(10), dp(10)))
        self._lbl_stars, chips = chip_kit.group(groups)
        self._nat_chips: Dict[int, QPushButton] = {}
        for stars in (5, 4, 3, 2, 1):
            self._nat_chips[stars] = chip_kit.chip(chips, f"{stars}★", self._apply_filters)
        self._lbl_type, chips = chip_kit.group(groups)
        self._arch_chips: Dict[str, QPushButton] = {}
        for arch, label in _ARCHETYPES:
            self._arch_chips[arch] = chip_kit.chip(chips, label, self._apply_filters)
        self._chip_2a, self._chip_skillups = ToggleSwitch("2A"), ToggleSwitch()
        for switch in (self._chip_2a, self._chip_skillups):
            switch.toggled.connect(self._apply_filters)
            side.addWidget(switch)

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
        for caption, key in ((self._lbl_element, "art_opt.type_attribute"), (self._lbl_stars, "collection.stars"), (self._lbl_type, "art_opt.type_type")):
            caption.setText(tr(key).upper())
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
        skill_max = {**db.skill_max_levels, **acc.skill_max_levels}
        worn: Dict[int, List[int]] = {}
        for rune in acc.runes:
            if int(rune.occupied_type or 0) == 1:
                worn.setdefault(int(rune.occupied_id or 0), []).append(rune.set_id)
        for unit in acc.units_by_id.values():
            if int(unit.unit_class or 0) < 6:
                continue
            info = db.get(int(unit.unit_master_id or 0))
            if info is None or int(info.awaken_level or 0) <= 0 or int(info.natural_stars or 0) <= 0:
                continue
            sets = [sid for sid, _worn, _needed, active in set_progress(worn.get(int(unit.unit_id), ())) if active]
            tile = _MonsterTile(self, info, unit, _icon_for(db, int(unit.unit_master_id or 0), self._assets_dir),
                                _count_missing_skillups(unit, skill_max), sets, self._grid)
            tile.hide()
            self._tiles.append(tile)

    def _apply_filters(self, *_args) -> None:
        if not self._tiles:
            self._grid.set_groups([])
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
        self._grid.set_groups(self._grouped(shown))

        missing = sum(t.missing for t in shown)
        text = tr("collection.count", shown=len(shown), total=len(self._tiles))
        if missing:
            text += "  ·  " + tr("collection.missing_total", n=missing)
        self._count_label.setText(text)
        self._hint.setText(tr("collection.no_match"))
        self._hint.setVisible(not shown)
        self._reset_btn.setVisible(bool(needle or elems or nats or archs or only_2a or only_missing))

    def _grouped(self, tiles: List[_MonsterTile]) -> List[Tuple[str, List[_MonsterTile]]]:
        """Sorted by stars or element, every value gets its own heading."""
        def heading(tile: _MonsterTile) -> str:
            if self._sort.currentData() == "nat":
                return f"<span style='color:#ffc94d'>{'★' * int(tile.info.natural_stars or 0)}</span>"
            if self._sort.currentData() == "element":
                return f"<b style='color:{tile._elem.name()}'>{tr(f'collection.elem.{tile.element}')}</b>"
            return ""

        groups: Dict[str, List[_MonsterTile]] = {}
        for tile in tiles:
            groups.setdefault(heading(tile), []).append(tile)
        dim = _theme.C["text_dim"]
        return [(f"<span style='font-size:13pt'>{head}</span> &nbsp;<span style='color:{dim}'>{len(group)}</span>" if head else "",
                 group) for head, group in groups.items()]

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
        MonsterDetailDialog(tile.info, tile.unit, self._account, self._monster_db, self._assets_dir, self).exec()
