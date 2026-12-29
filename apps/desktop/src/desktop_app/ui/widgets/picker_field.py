from __future__ import annotations

import time
from typing import Any, Callable, Dict, Sequence, Set

from PySide6.QtCore import QEvent, QPoint, QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QToolButton, QVBoxLayout, QWidget

from desktop_app.i18n import tr
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp
from desktop_app.ui.widgets.chips import FlowLayout
from desktop_app.ui.widgets.close_button import CloseButton


class PickerField(QFrame):
    """Multi-select field: the chosen options as removable chips, a click opens a grid of all options.

    Nothing chosen means "any". ``suggested`` holds the chosen keys that came from the community
    trends; their chips are marked until the user changes them.
    """

    selection_changed = Signal()  # user edits only

    def __init__(self, title: str, groups: Sequence[Sequence[Any]], label: Callable[[Any], str],
                 icon: Callable[[Any], QIcon] | None = None, tooltip: Callable[[Any], str] | None = None,
                 parent: QWidget | None = None, empty_key: str = "ui.any"):
        super().__init__(parent)
        self.setObjectName("pickerField")
        self._title = title
        self._empty_key = empty_key  # what no choice means here
        self._groups = groups
        self._keys = [key for group in groups for key in group]
        self._label, self._icon, self._tooltip = label, icon, tooltip or label
        self.checked: Set[Any] = set()
        self.suggested: Set[Any] = set()
        self._tiles: Dict[Any, QToolButton] = {}
        self._popup: QFrame | None = None
        self._closed_at = 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumHeight(dp(40))

        row = QHBoxLayout(self)
        row.setContentsMargins(dp(6), dp(5), dp(8), dp(5))
        row.setSpacing(dp(6))
        self._flow = FlowLayout(spacing=dp(5))
        row.addLayout(self._flow, 1)
        self.clear_button = CloseButton(tr("picker.clear"), size=20)
        self.clear_button.clicked.connect(lambda: self._edit(set()))
        row.addWidget(self.clear_button)
        arrow = QLabel("▾")
        arrow.setObjectName("pickerHint")
        row.addWidget(arrow)
        self._hint = QLabel()
        self._hint.setObjectName("pickerHint")
        self._hint.setFixedHeight(dp(28))
        c = _theme.C
        self.setStyleSheet(
            f"""
            QFrame#pickerField {{ background: {c['bg_input']}; border: 1px solid {c['border']}; border-radius: {dp(8)}px; }}
            QFrame#pickerField:hover, QFrame#pickerField:focus {{ border-color: {c['accent']}; }}
            QFrame#pickerField:disabled {{ background: transparent; border-color: {c['border']}; }}
            QLabel#pickerHint {{ color: {c['text_dim']}; background: transparent; border: none; }}
            QLabel#pickerHint:disabled {{ color: {c['text_disabled']}; }}
            QPushButton {{
                background: {c['bg_card']}; color: {c['text']}; font-weight: 600;
                border: 1px solid {c['border']}; border-radius: {dp(6)}px;
                padding: 0 {dp(8)}px; min-height: {dp(26)}px; max-height: {dp(26)}px;
            }}
            QPushButton:hover {{ border-color: {c['red']}; }}
            QPushButton[communitySuggestion="true"] {{ color: {c['purple']}; border-color: {c['purple']}; }}
            """
        )
        self._refresh()

    # -- state -----------------------------------------------------------

    def set_checked(self, keys) -> None:
        """Set the selection from code: no signal, and it is no suggestion until marked as one."""
        self.checked = {key for key in keys if key in self._keys}
        self.suggested = set()
        self._refresh()

    def mark_community_suggestions(self) -> None:
        self.suggested = set(self.checked)
        self._refresh()

    def retranslate(self) -> None:
        self.clear_button.setToolTip(tr("picker.clear"))
        if self._popup is not None:  # its texts are built with it
            self._popup.deleteLater()
            self._popup = None
        self._tiles = {}
        self._refresh()

    def toggle(self, key: Any) -> None:
        self._edit(self.checked ^ {key})

    def _edit(self, keys: Set[Any]) -> None:
        self.checked = keys
        self._refresh()
        self.selection_changed.emit()

    def _selectable(self, key: Any) -> bool:
        return True

    def _refresh(self) -> None:
        self.suggested &= self.checked
        while self._flow.count():
            old = self._flow.takeAt(0).widget()
            if old is not self._hint:
                old.hide()
                old.deleteLater()  # may be the chip whose click got us here
        chosen = [key for key in self._keys if key in self.checked]
        for key in chosen:
            self._flow.addWidget(self._chip(key))
        self._hint.setText(self._title if chosen else f"{self._title} · {tr(self._empty_key).lower()}")
        self._flow.addWidget(self._hint)
        self.clear_button.setVisible(bool(chosen))
        self.setAccessibleName(f"{self._title}: {', '.join(map(self._label, chosen)) or tr(self._empty_key)}")
        for key, tile in self._tiles.items():
            tile.setChecked(key in self.checked)
            tile.setEnabled(self._selectable(key))
        self.updateGeometry()

    def _chip(self, key: Any) -> QPushButton:
        chip = QPushButton(f"{self._label(key)}  ✕")
        chip.setAccessibleName(tr("picker.remove", name=self._label(key)))
        chip.setProperty("pickerKey", key)
        chip.setProperty("communitySuggestion", key in self.suggested)
        chip.setProperty("glowColor", _theme.C["red"])
        chip.setToolTip(tr("picker.remove", name=self._label(key)))
        chip.setFocusPolicy(Qt.NoFocus)  # the field takes the focus; its grid does the same by keyboard
        if self._icon is not None:
            chip.setIcon(self._icon(key))
            chip.setIconSize(QSize(dp(18), dp(18)))
        chip.clicked.connect(lambda _on=False, k=key: self.toggle(k))
        return chip

    # -- popup -----------------------------------------------------------

    def _build_popup(self) -> QFrame:
        c = _theme.C
        popup = QFrame(self, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WA_TranslucentBackground)  # rounded corners
        popup.installEventFilter(self)
        outer = QVBoxLayout(popup)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QFrame()
        body.setObjectName("pickerBody")
        outer.addWidget(body)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(dp(14), dp(14), dp(14), dp(10))
        lay.setSpacing(dp(12))
        for group in self._groups:
            grid = QGridLayout()
            grid.setSpacing(dp(7))
            for i, key in enumerate(group):
                grid.addWidget(self._tile(key), i // 6, i % 6)
            grid.setColumnStretch(6, 1)
            lay.addLayout(grid)
        line = QFrame()
        line.setObjectName("pickerLine")
        line.setFixedHeight(1)
        lay.addWidget(line)
        close = QPushButton(tr("btn.close"))
        close.clicked.connect(popup.hide)
        lay.addWidget(close, 0, Qt.AlignRight)
        popup.setStyleSheet(
            f"""
            QFrame#pickerBody {{ background: {c['popup_bg']}; border: 1px solid {c['border_hover']}; border-radius: {dp(10)}px; }}
            QFrame#pickerLine {{ background: {c['border']}; }}
            QToolButton {{
                background: {c['bg_card']}; color: {c['text']}; font-weight: 700;
                border: 1px solid {c['border']}; border-radius: {dp(7)}px;
            }}
            QToolButton:hover, QToolButton:focus {{ border-color: {c['accent']}; }}
            QToolButton:checked {{ background: {c['highlight_bg']}; border: 2px solid {c['accent']}; }}
            QToolButton:disabled {{ background: transparent; border-color: {c['tab_pane']}; color: {c['text_disabled']}; }}
            QPushButton {{ min-height: {dp(24)}px; max-height: {dp(24)}px; padding: {dp(4)}px {dp(14)}px; }}
            """
        )
        return popup

    def _tile(self, key: Any) -> QToolButton:
        tile = QToolButton()
        tile.setCheckable(True)
        tile.setFixedSize(dp(78), dp(42))
        tile.setCursor(Qt.PointingHandCursor)
        tile.setFocusPolicy(Qt.StrongFocus)
        tile.setToolTip(self._tooltip(key))
        tile.setAccessibleName(self._label(key))
        if self._icon is not None:
            tile.setIcon(self._icon(key))
            tile.setIconSize(QSize(dp(27), dp(27)))
        else:
            tile.setText(self._label(key))
        tile.clicked.connect(lambda _on=False, k=key: self.toggle(k))
        self._tiles[key] = tile
        return tile

    def open_popup(self) -> None:
        if not self.isEnabled():
            return
        if self._popup is None:
            self._popup = self._build_popup()
            self._refresh()
        self._popup.adjustSize()
        pos = self.mapToGlobal(QPoint(0, self.height() + dp(4)))
        screen = self.screen().availableGeometry()
        pos.setX(max(screen.left(), min(pos.x(), screen.right() - self._popup.width())))
        if pos.y() + self._popup.height() > screen.bottom():
            pos.setY(self.mapToGlobal(QPoint(0, 0)).y() - self._popup.height() - dp(4))
        self._popup.move(pos)
        self._popup.show()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if obj is self._popup and event.type() == QEvent.Hide:
            self._closed_at = time.monotonic()
        return super().eventFilter(obj, event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        # Qt closes the popup on a press outside and then replays that press here: a click on the
        # open field must close it, not open it again.
        if event.button() == Qt.LeftButton and time.monotonic() - self._closed_at > 0.15:
            self.open_popup()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key_Space, Qt.Key_Down):
            self.open_popup()
        else:
            super().keyPressEvent(event)
