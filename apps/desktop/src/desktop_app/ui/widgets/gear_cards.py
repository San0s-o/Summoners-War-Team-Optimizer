"""All runes and artifacts of one monster as the cards of the inventory pages, each with its wearer and what it gains."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Tuple

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen

from desktop_app.domain.models import Artifact, Rune, projected_mainstat_value
from desktop_app.i18n import tr
from desktop_app.ui import artifact_optimization_widget as artifact_cards
from desktop_app.ui import rune_optimization_widget as rune_cards
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.widgets.card_grid import CardDelegate, CardGridView, CardStrip, draw_text, font


@dataclass
class Slot:
    """One rune slot or artifact type of one side."""
    card: object = None  # empty slot without
    kept: bool = False


class _SlotDelegate(CardDelegate):
    """The known rune and artifact cards; what stays as it is steps back on both sides."""

    def __init__(self, view: CardGridView, card: CardDelegate, empty: str):
        super().__init__(view)
        self._card, self._empty = card, empty

    def paint_card(self, p: QPainter, rect, row: Slot, hovered: bool, base: QFont) -> None:
        if row.card is not None:
            p.setOpacity(0.45 if row.kept and not hovered else 1.0)
            self._card.paint_card(p, rect, row.card, hovered, base)
            return
        p.setPen(QPen(QColor(_theme.C["border"]), 1, Qt.DashLine))
        p.drawRoundedRect(QRectF(rect).adjusted(1, 1, -1, -1), dp(10), dp(10))
        draw_text(p, QRectF(rect), self._empty, font(base), QColor(_theme.C["text_dim"]), Qt.AlignCenter)


def gear_strips(icon_fn: Callable[[int], QIcon]) -> Tuple[CardStrip, CardStrip]:
    """The six rune slots and the two artifacts; *icon_fn*: unit id -> icon of the wearer."""
    runes = CardStrip((3, 2, 1), dp(285), dp(244), lambda slot: _rune_tooltip(slot.card) if slot.card else "")
    runes.setItemDelegate(_SlotDelegate(runes, rune_cards._RuneCardDelegate(runes, icon_fn), tr("artifact.no_rune")))
    # wider than the runes: the value stands at the end of the long effect texts
    artifacts = CardStrip((2, 1), dp(400), artifact_cards.CARD_HEIGHT, lambda slot: artifact_cards._row_tooltip(slot.card) if slot.card else "")
    artifacts.setItemDelegate(_SlotDelegate(
        artifacts, artifact_cards._ArtifactCardDelegate(artifacts, icon_fn), tr("artifact.no_artifact")))
    return runes, artifacts


def compare_gear(old: Dict[int, object], new: Dict[int, object], slots: range, uid: int, owner_of: Dict[int, int],
                 name_of: Callable[[int], str]) -> Tuple[List[Slot], List[Slot]]:
    """Every slot before and after. The new card says whom to take the item from and what it gains."""
    pairs = [_compare(old.get(slot), new.get(slot), uid, owner_of, name_of) for slot in slots]
    return [before for before, _after in pairs], [after for _before, after in pairs]


def _compare(old_item, new_item, uid: int, owner_of: Dict[int, int], name_of: Callable[[int], str]) -> Tuple[Slot, Slot]:
    old, new = (_card(item) if item is not None else None for item in (old_item, new_item))
    kept = new is not None and new_item == old_item
    if new is not None:
        item_id = new_item.rune_id if isinstance(new_item, Rune) else new_item.artifact_id
        owner = owner_of.get(item_id) or new.monster_uid
        new.monster_uid = uid if kept else owner
        new.monster = tr("result.stays") if kept else name_of(owner) if owner else ""
        new.change = new.eff - old.eff if old is not None and not kept else None
    if old is not None:
        old.monster_uid = 0
        if isinstance(old_item, Rune):  # nobody grinds or converts what comes off
            for sub in old.subs:
                sub.plan = dict.fromkeys(sub.plan, "")
        else:
            old.plan, old.eff_max = (-1, ""), old.eff
    return Slot(old, kept), Slot(new, kept)


def _card(item: Rune | Artifact):
    if not isinstance(item, Rune):
        return artifact_cards._build_row(item, "")
    card = rune_cards._build_row(item, "")
    if 12 <= int(item.upgrade_curr or 0) < 15:  # counts as +15
        card.level = f"+{item.upgrade_curr}→15"
        card.main = rune_cards._stat_text(item.pri_eff[0], projected_mainstat_value(item))
    return card


def _rune_tooltip(card: rune_cards._RuneRow) -> str:
    html = rune_cards._row_tooltip(card)
    if card.level:
        level, now = card.rune.upgrade_curr, rune_cards._stat_text(*card.rune.pri_eff[:2])
        html += f"<p>{tr('result.rune_projected', level=level, projected=card.main, current=now)}</p>"
    return html
