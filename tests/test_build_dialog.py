from threading import Event

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QIcon
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QPushButton, QWidget

from desktop_app.domain.models import AccountData, Unit
from desktop_app.domain.presets import Build, BuildStore
from desktop_app.i18n import tr
from desktop_app.ui.dialogs import build_dialog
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
    dialog._nav_switch.setCurrentIndex(1)  # the priority view shows the monsters of all teams in one list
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
            # the team view follows, and the header says where the monster stands
            assert dialog._order_section._team_order_lists[0].currentRow() == row
            assert editor._position.text() == f"{tr('build.turn', n=row + 1)} · {tr('build.priority_n', n=row + 1)}"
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

        next(b for b in dialog.findChildren(QPushButton) if b.text() == tr("btn.restore_saved_preset")).click()
        assert order.team_order_by_lists() == [[1, 2, 3]]
        assert badges() == ["1", "2", "3"]
    finally:
        dialog.reject()


def test_off_optimizer_dialog_has_no_second_order_list(tmp_path, monkeypatch):
    # The team list is the turn order there; the optimization-order list would contradict it.
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    units = [(1, "Zaiross"), (2, "Galleon"), (3, "Tiana")]
    dialog = BuildDialog(
        parent, "Builds", units, BuildStore(tmp_path / "builds.json"), "off_optimizer", None,
        lambda uid: QIcon(), order_teams=[units],
    )
    try:
        app.processEvents()
        assert not dialog._unit_list.isVisible()
        dialog._order_section._move_unit(0, 3, -1)
        assert dialog._optimize_order_by_unit() == {1: 1, 3: 2, 2: 3}
        # picking a monster in the team list still opens its build
        order_list = dialog._order_section._team_order_lists[0]
        order_list.setCurrentRow(2)
        app.processEvents()
        assert dialog._unit_editor_stack.currentWidget()._unit_id == 2
    finally:
        dialog.reject()


def test_current_runes_chip_loads_this_monster_and_its_arrow_loads_all(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(build_dialog, "can_load_current_runes", lambda *_: True)
    parent = QWidget()
    units = [(1, "Sylvia"), (2, "Brita")]
    dialog = BuildDialog(parent, "Builds", units, BuildStore(tmp_path / "builds.json"), "rta", None, lambda uid: QIcon())
    loaded = []
    monkeypatch.setattr(dialog, "_load_current_runes", loaded.append)
    try:
        app.processEvents()
        editor = dialog._unit_editor_stack.currentWidget()
        current, arrow = [b for b in editor.findChildren(QPushButton) if b.property("split")][:2]
        assert current.text() == tr("build.current")
        current.click()
        arrow.findChild(QMenu).actions()[0].trigger()
        assert loaded == [[1], [1, 2]]
    finally:
        dialog.reject()


def test_community_suggestions_color_only_untouched_builds(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setattr(build_dialog, "build_trends_opt_in_enabled", lambda: True)
    monkeypatch.setattr(build_dialog, "_rune_prefs_path", lambda: tmp_path / "rune-preferences.json")
    app = QApplication.instance() or QApplication([])
    parent = QWidget()
    units = [(1, "Sylvia"), (2, "Brita"), (3, "Kumar")]
    account = AccountData(
        units_by_id={uid: Unit(uid, 30000 + uid, 1, 40, 6, 700, 700, 700, 100, 15, 0, 15, 50)
                     for uid, _ in units},
        server_id=6,
    )
    store = BuildStore(tmp_path / "builds.json")
    store.set_unit_builds("siege", 2, [Build(set_options=[["Swift", "Will"]])])
    ready = Event()
    requests = []

    def fetch(mode, monster_ids, server_id):
        requests.append((mode, monster_ids, server_id))
        ready.wait(2)
        return {
            mid: (build_dialog.BuildPreferenceTrend(
                mode, mid, [[13, 15]], {2: ["SPD"], 4: ["HP%"]}, [], {"attribute": ["HP"]},
                {"attribute": [200]}, 15, 5, 0.8, 0.0,
            ), False)
            for mid in monster_ids
        }

    monkeypatch.setattr(build_dialog, "_editor_trends", fetch)
    dialog = BuildDialog(parent, "Build-Einstellungen", units, store, "siege", account, lambda _: QIcon())
    try:
        dialog._ensure_editor_page(2)
        dialog._ensure_editor_page(3)
        untouched = dialog._editor_refs(1)
        saved = dialog._editor_refs(2)
        edited = dialog._editor_refs(3)
        edited.ms2.toggle("HP%")
        assert untouched.ms2.checked_values() == []
        ready.set()
        for _ in range(50):
            QTest.qWait(20)
            if dialog._community_trends_loaded:
                break
        assert requests == [("siege", [30001, 30003], 6)]
        assert untouched.set1.checked_ids() == [13]
        assert untouched.set1.suggested == {13}
        assert untouched.ms2.suggested == {"SPD"}
        assert untouched.art_attr_focus.currentData() == "HP"
        assert untouched.art_attr_focus._group.checkedButton().property("communitySuggestion")
        assert saved.set1.checked_ids() == [3]
        assert not saved.set1.suggested
        assert edited.ms2.checked_values() == ["HP%"]
        untouched.ms2.toggle("SPD")
        assert not untouched.ms2.suggested
        assert untouched.ms4.suggested == {"HP%"}
    finally:
        ready.set()
        dialog.reject()


def test_in_game_statistics_fill_gaps_in_community_trends(tmp_path, monkeypatch):
    mid = 31214
    community = build_dialog.BuildPreferenceTrend(
        "siege", mid, [[13, 15]], {2: ["SPD"]}, [], {}, {}, 15, 5, 0.8, 0.0,
    )
    monkeypatch.setattr(build_dialog, "user_data_dir", lambda: tmp_path)
    monkeypatch.setattr(build_dialog, "fetch_build_preference_trends", lambda **_: {mid: community})
    stats = {
        "rune": {
            "runeset": [{"set_list": [3, 15], "count": 75}],
            "primary_effect": [{"slot_id": 6, "effect_id": 2, "count": 75}],
        },
        "artifact": {
            "primary_effect": [
                {"slot_id": 1, "effect_id": 101, "count": 5},
                {"slot_id": 1, "effect_id": 100, "count": 10},
            ],
            "secondary_effect": [{"slot_id": 2, "effect_id": 300, "count": 4}],
        },
    }
    monkeypatch.setattr(build_dialog, "available_stats", lambda _, server, monster, kind="rune": stats[kind])
    trend, used_game = build_dialog._editor_trends("siege", [mid], 6)[mid]
    assert used_game
    assert trend.top_set_combos == [[13, 15]]
    assert trend.mainstats_by_slot[2] == ["SPD"]
    assert trend.mainstats_by_slot[6] == ["HP%"]
    assert trend.artifact_focus["attribute"] == ["HP", "ATK"]
    assert trend.artifact_substats["type"] == [300]
