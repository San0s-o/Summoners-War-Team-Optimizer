from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QIcon
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from desktop_app.domain.presets import BuildStore
from desktop_app.ui.dialogs.build_dialog import BuildDialog


class WindowShows(QObject):
    def __init__(self):
        super().__init__()
        self.windows = []

    def eventFilter(self, widget, event):
        if event.type() == QEvent.Show and isinstance(widget, QWidget) and widget.isWindow():
            self.windows.append(type(widget).__name__)
        return False


def test_selecting_an_unopened_monster_never_shows_an_extra_window(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    units = [(1, "Sylvia"), (2, "Brita"), (3, "Kumar")]
    dialog = BuildDialog(
        parent, "Builds", units, BuildStore(tmp_path / "builds.json"), "siege", None,
        lambda uid: QIcon(), order_teams=[units],
    )
    app.processEvents()
    monitor = WindowShows()
    app.installEventFilter(monitor)
    try:
        for row in (1, 2, 0, 1):
            item = dialog._unit_list.item(row)
            point = dialog._unit_list.visualItemRect(item).center()
            QTest.mouseClick(dialog._unit_list.viewport(), Qt.LeftButton, pos=point)
            app.processEvents()
            editor = dialog._unit_editor_stack.currentWidget()
            assert editor._unit_id == units[row][0]
            assert editor.refs.min_hp.isVisible()
        assert not monitor.windows
    finally:
        app.removeEventFilter(monitor)
        dialog.reject()
