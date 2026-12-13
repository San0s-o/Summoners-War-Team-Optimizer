from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QIcon
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QWidget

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


def test_turn_order_is_numbered_and_movable_with_the_arrows(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    units = [(1, "Zaiross"), (2, "Galleon"), (3, "Tiana")]
    dialog = BuildDialog(
        parent, "Builds", units, BuildStore(tmp_path / "builds.json"), "off_optimizer", None,
        lambda uid: QIcon(), order_teams=[units],
    )
    order = dialog._order_section
    lw = order._team_order_lists[0]

    def badges():
        app.processEvents()
        return [lw.itemWidget(lw.item(i)).findChild(QLabel, "turnBadge").text() for i in range(lw.count())]

    try:
        assert badges() == ["1", "2", "3"]
        order._move_unit(0, 3, -1)  # Tiana one turn earlier
        order._move_unit(0, 1, 1)   # Zaiross one turn later
        assert order.team_order_by_lists() == [[3, 1, 2]]
        assert order.turn_order_by_unit() == {3: 1, 1: 2, 2: 3}
        assert badges() == ["1", "2", "3"]
        order._move_unit(0, 3, -1)  # already first: stays
        assert order.team_order_by_lists() == [[3, 1, 2]]
    finally:
        dialog.reject()
