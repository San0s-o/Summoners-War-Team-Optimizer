from types import SimpleNamespace

from PySide6.QtCore import QMimeData, QPointF, Qt
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QApplication, QListWidgetItem

from desktop_app.ui.main_window_sections import mode_actions
from desktop_app.ui.widgets.rta_order_grid import RtaOrderGrid


def test_dragging_rta_cards_across_rows_changes_optimizer_turn_order(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    grid = RtaOrderGrid()
    grid.resize(920, 400)
    window = SimpleNamespace(
        account=object(),
        rta_selected_list=grid,
        combo_quality_profile_rta=None,
        combo_workers_rta=None,
        spin_multi_pass_rta=None,
        lbl_rta_validate=None,
    )
    window._collect_rta_unit_ids = lambda: mode_actions.collect_rta_unit_ids(window)
    for uid in range(1, 7):
        item = QListWidgetItem(f"Monster {uid} | Lv 40")
        item.setData(Qt.UserRole, uid)
        grid.addItem(item)
    grid.show()
    app.processEvents()

    class GridDrop(QDropEvent):
        def source(self):
            return grid

    mime = QMimeData()

    def drop_at(x, y):
        event = GridDrop(QPointF(x, y), Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier)
        grid.dropEvent(event)
        assert event.isAccepted()
        app.processEvents()

    try:
        # Real drags land on the viewport; setMovement(Static) silently turns its drops off.
        assert grid.viewport().acceptDrops()
        first = grid.visualItemRect(grid.item(0))
        second = grid.visualItemRect(grid.item(1))
        assert second.top() == first.top()
        assert second.left() > first.left()
        last = grid.visualItemRect(grid.item(5))
        assert last.top() > first.top()

        grid.setCurrentRow(0)
        drop_at(last.right() - 3, last.center().y())
        assert window._collect_rta_unit_ids() == [2, 3, 4, 5, 6, 1]

        grid.clearSelection()
        grid.item(2).setSelected(True)
        grid.item(5).setSelected(True)
        drop_at(first.left() + 3, first.center().y())
        assert window._collect_rta_unit_ids() == [4, 1, 2, 3, 5, 6]

        request = {}
        monkeypatch.setattr(mode_actions, "run_mode_optimization", lambda _, **kwargs: request.update(kwargs))
        mode_actions.on_optimize_rta(window)
        assert request["unit_ids_in_order"] == [4, 1, 2, 3, 5, 6]
        assert request["team_turn_by_uid"] == {4: 1, 1: 2, 2: 3, 3: 4, 5: 5, 6: 6}

        mode_actions.on_rta_remove_monster(window)
        assert window._collect_rta_unit_ids() == [2, 3, 5, 6]
    finally:
        grid.close()
