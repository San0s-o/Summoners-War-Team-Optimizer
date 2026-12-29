"""Builder page for guild defs: one card per team, three big portraits each, empty defs folded away."""
from __future__ import annotations

from typing import Callable, List, Optional

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout,
    QWidget,
)

from desktop_app.i18n import tr
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.widgets.chips import FlowLayout
from desktop_app.ui.widgets.close_button import CloseButton
from desktop_app.ui.widgets.selection_combos import _UnitSearchComboBox
from desktop_app.ui.widgets.unit_slot_card import UnitSlotCard

_MIN_CARD_WIDTH = 450


def pill_style(colour: str) -> str:
    c = QColor(colour)
    rgb = f"{c.red()}, {c.green()}, {c.blue()}"
    return (
        f"color: {colour}; background: rgba({rgb}, 28); border: 1px solid rgba({rgb}, 100);"
        f" border-radius: {dp(9)}px; padding: {dp(1)}px {dp(9)}px; font-size: 10pt; font-weight: 600;"
    )


def restyle(widget: QWidget, style: str) -> None:
    if style != widget.styleSheet():  # setStyleSheet is slow, and every loaded slot refreshes the whole board
        widget.setStyleSheet(style)


class ToggleSwitch(QCheckBox):
    """A check box drawn as an on/off switch."""

    def sizeHint(self) -> QSize:  # noqa: N802
        text = self.fontMetrics().horizontalAdvance(self.text())
        return QSize(dp(38) + (dp(8) + text if text else 0), max(dp(24), self.fontMetrics().height() + dp(4)))

    minimumSizeHint = sizeHint

    def hitButton(self, pos) -> bool:  # noqa: N802
        return self.rect().contains(pos)

    def paintEvent(self, _event) -> None:  # noqa: N802
        c, on = _theme.C, self.isChecked()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        track = QRectF(1, (self.height() - dp(20)) / 2, dp(36), dp(20))
        p.setPen(QPen(QColor(c["accent"]), 1.5) if self.hasFocus() else Qt.NoPen)
        p.setBrush(QColor(c["accent_hover"] if on else c["border"]))
        p.drawRoundedRect(track, track.height() / 2, track.height() / 2)
        knob = dp(14)
        x = track.right() - knob - dp(3) if on else track.left() + dp(3)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["text"] if on else c["text_dim"]))
        p.drawEllipse(QRectF(x, track.center().y() - knob / 2, knob, knob))
        if self.text():
            p.setPen(QColor(c["text"] if on else c["text_dim"]))
            p.drawText(self.rect().adjusted(dp(46), 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, self.text())
        p.end()


class DefCard(QFrame):
    removed = Signal()

    def __init__(self, number: int, combos: List[_UnitSearchComboBox], check: Optional[QCheckBox], vertical: bool = True):
        """*number* 0 is the single team of the off optimizer."""
        super().__init__()
        self.setObjectName("defCard")
        self.number = number
        self.combos = combos
        self.check = check
        self.opened = False  # added by the user, stays visible while it is still empty
        self.slots = [UnitSlotCard(cmb, vertical=vertical) for cmb in combos]

        root = QVBoxLayout(self)
        root.setContentsMargins(dp(12), dp(9), dp(12), dp(12))
        root.setSpacing(dp(9))
        head = QHBoxLayout()
        head.setSpacing(dp(10))
        if check is not None:
            head.addWidget(check)
        self.title = QLabel()
        self.lead = QLabel()
        self.lead.setStyleSheet(pill_style("#ffc94d"))
        self.twin = QLabel()
        self.twin.setStyleSheet(pill_style(_theme.C["orange"]))
        self.paused = QLabel()
        self.paused.setStyleSheet(f"color: {_theme.C['text_dim']};")
        for label in (self.title, self.lead, self.twin):
            head.addWidget(label, 0, Qt.AlignVCenter)
        head.addStretch(1)
        head.addWidget(self.paused)
        self.remove_button = CloseButton(tr("tooltip.clear_defense"), 26)
        self.remove_button.clicked.connect(self.removed)
        head.addWidget(self.remove_button)
        root.addLayout(head)
        row = QHBoxLayout()
        row.setSpacing(dp(8))
        for slot in self.slots:
            row.addWidget(slot, 1)
        root.addLayout(row)
        self.retranslate()

    def unit_ids(self) -> List[int]:
        return [uid for uid in (int(cmb.currentData() or 0) for cmb in self.combos) if uid]

    def is_active(self) -> bool:
        return self.check is None or self.check.isChecked()

    def retranslate(self) -> None:
        self.title.setText(tr("label.defense", n=self.number) if self.number else tr("label.team"))
        self.paused.setText(tr("builder.paused"))
        self.remove_button.setToolTip(tr("tooltip.clear_defense" if self.number else "tooltip.clear_team"))
        self.combos[0].setToolTip(tr("tooltip.team_slot_leader"))
        if self.check is not None:
            self.check.setToolTip(tr("tooltip.siege_optimize_check"))
        for slot in self.slots:
            slot.clear_button.setToolTip(tr("tooltip.clear_slot"))

    def refresh(self, lead: str, twin: str) -> None:
        c, on = _theme.C, self.is_active()
        self.lead.setText(lead)
        self.lead.setVisible(bool(lead) and on)
        self.twin.setText(twin)
        self.twin.setVisible(bool(twin))
        self.paused.setVisible(not on and not twin)  # the switch says it too; the header has no room for both
        restyle(self.title, f"font-size: 13.5pt; font-weight: 700; color: {c['text' if on else 'text_disabled']};")
        lit = on and bool(self.unit_ids())
        restyle(
            self,
            f"QFrame#defCard {{ background: {c['bg_mid']}; border: 1px solid {c['accent_bg' if lit else 'border']};"
            f" border-radius: {dp(13)}px; }}"
        )
        for slot in self.slots:
            slot.set_dimmed(not on)


class DefBoard(QScrollArea):
    """Grid of DefCards. Defs without monsters are hidden behind one "add def" tile."""

    changed = Signal()

    def __init__(self, combo_rows: List[List[_UnitSearchComboBox]], checks: List[QCheckBox],
                 lead_fn: Callable[[int], str], twin_key: Callable[[int], object], name_fn: Callable[[int], str]):
        super().__init__()
        self._lead_fn, self._twin_key, self._name_fn = lead_fn, twin_key, name_fn
        self._shown: tuple = ()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        self._grid = QGridLayout(body)
        self._grid.setContentsMargins(0, 0, dp(4), 0)
        self._grid.setSpacing(dp(12))
        self._grid.setAlignment(Qt.AlignTop)
        self.setWidget(body)

        self.cards = [
            DefCard(i + 1, row, checks[i] if checks else None) for i, row in enumerate(combo_rows)
        ]
        for card in self.cards:
            card.setParent(body)
            card.removed.connect(lambda c=card: self._remove(c))
            if card.check is not None:
                card.check.toggled.connect(self.refresh)
            for cmb in card.combos:
                cmb.field_synced.connect(self.refresh)
        self.add_tile = QPushButton(body)
        self.add_tile.setObjectName("addDef")
        self.add_tile.setCursor(Qt.PointingHandCursor)
        self.add_tile.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)  # as high as the cards next to it
        self.add_tile.clicked.connect(self.add_def)
        self.refresh()

    def add_def(self) -> None:
        card = next((c for c in self.cards if not self._is_shown(c)), None)
        if card is None:
            return
        card.opened = True
        if card.check is not None:
            card.check.setChecked(True)
        self.refresh()
        card.combos[0].setFocus()
        self.ensureWidgetVisible(card)

    def _remove(self, card: DefCard) -> None:
        card.opened = False
        for cmb in card.combos:
            cmb.clear_selection()
        self.refresh()

    def _is_shown(self, card: DefCard) -> bool:
        return card.opened or bool(card.unit_ids())

    def retranslate(self) -> None:
        for card in self.cards:
            card.retranslate()
        self.refresh()

    def refresh(self, *_args) -> None:
        if not any(self._is_shown(c) for c in self.cards):
            self.cards[0].opened = True
        for card in self.cards:
            ids = card.unit_ids()
            leader = int(card.combos[0].currentData() or 0)
            card.refresh(self._lead_fn(leader) if leader else "", self._twin_text(card, ids))
        self._arrange()
        self.changed.emit()

    def _twin_text(self, card: DefCard, ids: List[int]) -> str:
        """The first monster of this def that an earlier def already uses."""
        for uid in ids:
            for other in self.cards[:card.number - 1]:
                if self._twin_key(uid) in {self._twin_key(o) for o in other.unit_ids()}:
                    return tr("builder.also_in", name=self._name_fn(uid), n=other.number)
        return ""

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._arrange()

    def _arrange(self) -> None:
        shown = [c for c in self.cards if self._is_shown(c)]
        columns = max(1, min(4, self.viewport().width() // dp(_MIN_CARD_WIDTH)))
        free = len(self.cards) - len(shown)
        self.add_tile.setText(f"+\n{tr('builder.add')}\n{tr('builder.add_free', n=free, total=len(self.cards))}")
        c = _theme.C
        restyle(
            self.add_tile,
            f"QPushButton#addDef {{ background: transparent; border: 2px dashed {c['border']}; color: {c['text_dim']};"
            f" border-radius: {dp(13)}px; font-size: 12pt; font-weight: 600; min-height: {dp(200)}px; }}"
            f"QPushButton#addDef:hover, QPushButton#addDef:focus {{ border-color: {c['accent']}; color: {c['accent']}; }}"
        )
        layout = (columns, tuple(card.number for card in shown))
        if layout == self._shown:
            return
        self._shown = layout
        items: List[QWidget] = [*shown, *([self.add_tile] if free else [])]
        for w in (*self.cards, self.add_tile):
            self._grid.removeWidget(w)
            w.setVisible(w in items)
        for i, w in enumerate(items):
            self._grid.addWidget(w, i // columns, i % columns)
        for col in range(4):
            self._grid.setColumnStretch(col, 1 if col < columns else 0)


class ActionBar(QFrame):
    """Text left, primary button right; the other controls sit between them or wrap below in a narrow window."""

    def __init__(self, text: QWidget, controls: List[QWidget], primary: QPushButton):
        super().__init__()
        self.setObjectName("defActionBar")
        self.setStyleSheet(
            f"QFrame#defActionBar {{ background: {_theme.C['bg_mid']}; border: 1px solid {_theme.C['border']};"
            f" border-radius: {dp(12)}px; }}"
        )
        self._text, self._controls, self._primary = text, controls, primary
        self._wide: Optional[bool] = None
        self._middle = QWidget()
        flow = FlowLayout(self._middle, spacing=dp(10))
        for w in controls:
            flow.addWidget(w)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(dp(16), dp(10), dp(12), dp(10))
        self._grid.setSpacing(dp(12))
        self._grid.setColumnStretch(0, 1)
        self._arrange()

    def event(self, event) -> bool:
        handled = super().event(event)
        if event.type() in (QEvent.Resize, QEvent.LayoutRequest):  # LayoutRequest: a control appeared or went
            self._arrange()
        return handled

    def _arrange(self) -> None:
        middle = sum(w.sizeHint().width() + dp(10) for w in self._controls if not w.isHidden())
        wide = self.width() >= dp(330) + middle + self._primary.sizeHint().width()
        self._middle.setMinimumWidth(middle if wide else 0)
        if wide == self._wide:
            return
        self._wide = wide
        for w in (self._text, self._middle, self._primary):
            self._grid.removeWidget(w)
        self._grid.addWidget(self._text, 0, 0)
        self._grid.addWidget(self._primary, 0, 2 if wide else 1)
        if wide:
            self._grid.addWidget(self._middle, 0, 1, Qt.AlignVCenter)
        else:
            self._grid.addWidget(self._middle, 1, 0, 1, 2)
