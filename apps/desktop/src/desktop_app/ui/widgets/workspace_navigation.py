from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QTabWidget


class WorkspaceNavigation(QListWidget):
    """Vertical navigation for the workspace pages, in their saved order."""

    def __init__(self, pages: QTabWidget, parent=None):
        super().__init__(parent)
        self.pages = pages
        self.setObjectName("workspaceNavigation")
        self.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setUniformItemSizes(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pages.tabBar().hide()
        self.currentRowChanged.connect(self._select_page)
        pages.currentChanged.connect(self.setCurrentRow)

    def refresh(self) -> None:
        with QSignalBlocker(self):
            self.clear()
            for row in range(self.pages.count()):
                item = QListWidgetItem(self.pages.tabText(row).replace("&&", "&"))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
                item.setData(Qt.ItemDataRole.UserRole, row)
                if row == 0:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDragEnabled)
                self.addItem(item)
            self.setCurrentRow(self.pages.currentIndex())

    def _select_page(self, row: int) -> None:
        if row >= 0:
            self.pages.setCurrentIndex(row)

    def dropEvent(self, event) -> None:
        item = self.currentItem()
        if item is None:
            event.ignore()
            return
        source = item.data(Qt.ItemDataRole.UserRole)
        if source == 0:
            event.ignore()
            return
        with QSignalBlocker(self):
            super().dropEvent(event)
            for row in range(self.count()):
                if self.item(row).data(Qt.ItemDataRole.UserRole) == source:
                    self.pages.tabBar().moveTab(source, max(1, row))
                    break
        self.refresh()
