from __future__ import annotations


from PySide6.QtCore import Qt, QModelIndex, Signal, QSize, QSortFilterProxyModel, QRegularExpression, QTimer
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QStandardItemModel
from PySide6.QtWidgets import (
    QWidget, QComboBox, QCompleter,
)

from desktop_app.i18n import tr
from desktop_app.ui import theme as _theme
from desktop_app.ui.dpi import dp


class _NoScrollComboBox(QComboBox):
    """ComboBox that ignores mouse-wheel events to prevent accidental changes."""

    def wheelEvent(self, event):
        event.ignore()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.isEditable():  # the app style drops Qt's own arrow
            painter = QPainter(self)
            painter.setPen(QColor(_theme.C["text_dim"]))
            painter.drawText(self.rect().adjusted(0, 0, -dp(9), 0), Qt.AlignRight | Qt.AlignVCenter, "▾")


class _UnitSearchComboBox(_NoScrollComboBox):
    """Unit combo with in-popup text filtering."""

    field_synced = Signal()  # the field shows the selected monster again (also after a new import)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._suspend_filter: bool = False
        self._proxy_model = QSortFilterProxyModel(self)
        self._proxy_model.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self._proxy_model.setFilterKeyColumn(0)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.NoInsert)
        self._completer = QCompleter(self._proxy_model, self)
        self._completer.setCaseSensitivity(Qt.CaseInsensitive)
        self._completer.setFilterMode(Qt.MatchContains)
        self._completer.setCompletionMode(QCompleter.PopupCompletion)
        self._completer.activated.connect(self._on_completer_activated)
        self._completer.popup().pressed.connect(self._on_completer_popup_clicked)
        self._completer.popup().clicked.connect(self._on_completer_popup_clicked)
        self.setCompleter(self._completer)
        line_edit = self.lineEdit()
        if line_edit is not None:
            line_edit.setClearButtonEnabled(False)
            line_edit.setPlaceholderText(tr("main.search_placeholder"))
            line_edit.textChanged.connect(self._on_filter_text_edited)
        self.activated.connect(self._on_item_activated)
        self.currentIndexChanged.connect(lambda _index: self._sync_line_edit_to_current())

    # False when a UnitSlotCard draws the portrait next to the field.
    show_field_icon: bool = True
    # Set by slots that show element and speed themselves: the field then only holds this role's text.
    field_role: int | None = None

    def set_unit_icon_size(self, size: QSize) -> None:
        """Icon size of the dropdown list; the field itself only shows it when show_field_icon."""
        self.setIconSize(size if self.show_field_icon else QSize(0, 0))  # also resizes view() icons
        self.view().setIconSize(size)

    def set_filter_suspended(self, suspended: bool) -> None:
        self._suspend_filter = bool(suspended)

    def set_source_model(self, model: QStandardItemModel) -> None:
        self._proxy_model.setSourceModel(model)
        self.setModel(model)
        self._completer.setModel(self._proxy_model)

    def showPopup(self) -> None:
        super().showPopup()
        QTimer.singleShot(0, self._focus_search_field)

    def hidePopup(self) -> None:
        super().hidePopup()
        self._clear_filter()
        self._sync_line_edit_to_current()

    def _on_filter_text_edited(self, text: str) -> None:
        if self._suspend_filter:
            return
        line_edit = self.lineEdit()
        # Ignore programmatic text updates while loading many combos.
        # This prevents completer popups from appearing during bulk assignments.
        if line_edit is None or not line_edit.hasFocus():
            return
        query = (text or "").strip()
        if not query:
            self._proxy_model.setFilterRegularExpression(QRegularExpression())
            self._completer.popup().hide()
            return
        escaped = QRegularExpression.escape(query)
        self._proxy_model.setFilterRegularExpression(
            QRegularExpression(f".*{escaped}.*", QRegularExpression.CaseInsensitiveOption)
        )
        self._completer.complete()

    def _clear_filter(self) -> None:
        self._proxy_model.setFilterRegularExpression(QRegularExpression())
        self._completer.popup().hide()

    def _focus_search_field(self) -> None:
        line_edit = self.lineEdit()
        if line_edit is None:
            return
        line_edit.setFocus(Qt.PopupFocusReason)
        line_edit.selectAll()

    def _sync_line_edit_to_current(self) -> None:
        line_edit = self.lineEdit()
        if line_edit is None:
            return
        current_uid = int(self.currentData(Qt.UserRole) or 0)
        current_text = line_edit.text()
        if current_uid == 0:
            current_text = ""
        elif not current_text or current_text == self.itemText(self.currentIndex()):  # else: a search in progress
            current_text = str(self.currentData(self.field_role or Qt.DisplayRole) or "")
        line_edit.blockSignals(True)
        line_edit.setText(current_text)
        # Show the monster name, not the tail ("· Lv40 · 152 SPD") of a long entry.
        line_edit.setCursorPosition(0)
        line_edit.blockSignals(False)
        self.field_synced.emit()

    def setCurrentIndex(self, index: int) -> None:  # noqa: N802
        super().setCurrentIndex(index)  # writes the full item text into the field, even for the same index
        self._sync_line_edit_to_current()

    def clear_selection(self) -> None:
        self.setCurrentIndex(0)

    def _on_item_activated(self, _index: int) -> None:
        self._clear_filter()
        self._sync_line_edit_to_current()

    def _on_completer_activated(self, _text: str) -> None:
        idx = self._completer.currentIndex()
        if not idx.isValid():
            return
        self._apply_completion_index(idx)

    def _on_completer_popup_clicked(self, index: QModelIndex) -> None:
        if not index.isValid():
            return
        self._apply_completion_index(index)

    def _apply_completion_index(self, completion_index: QModelIndex) -> None:
        # Prefer stable UID lookup because completer indices are not guaranteed to be
        # direct indices of our filter proxy model.
        uid = int(completion_index.data(Qt.UserRole) or 0)
        if uid > 0:
            row = self.findData(uid, role=Qt.UserRole)
            if row >= 0:
                self.setCurrentIndex(row)
                self._clear_filter()
                self._sync_line_edit_to_current()
                return

        src_idx = self._proxy_model.mapToSource(completion_index)
        if src_idx.isValid():
            self.setCurrentIndex(src_idx.row())
            self._clear_filter()
            self._sync_line_edit_to_current()
            return

        text = str(completion_index.data(Qt.DisplayRole) or "").strip()
        if text:
            row = self.findText(text, flags=Qt.MatchFixedString)
            if row >= 0:
                self.setCurrentIndex(row)
                self._clear_filter()
                self._sync_line_edit_to_current()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        line_edit = self.lineEdit()
        if line_edit is not None:
            key = event.key()
            if key in (Qt.Key_Return, Qt.Key_Enter):
                popup = self._completer.popup()
                if popup is not None and popup.isVisible():
                    idx = self._completer.currentIndex()
                    if idx.isValid():
                        self._apply_completion_index(idx)
                else:
                    self._sync_line_edit_to_current()
                event.accept()
                return
            if key == Qt.Key_Backspace:
                line_edit.backspace()
                event.accept()
                return
            if key == Qt.Key_Delete:
                line_edit.del_()
                event.accept()
                return
            text = event.text()
            if text and not (event.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)):
                line_edit.insert(text)
                event.accept()
                return
        super().keyPressEvent(event)
