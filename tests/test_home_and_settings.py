"""Start page and settings page."""
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QListWidget, QMainWindow, QWidget

from desktop_app import i18n
from desktop_app.domain.models import AccountData, Artifact, Rune, Unit
from desktop_app.engine.efficiency import fastest_builds, rune_spd
from desktop_app.services import license_service
from desktop_app.ui.main_window_sections import settings_section as settings
from desktop_app.ui.overview_widget import OverviewWidget
from desktop_app.ui.theme import apply_dark_palette


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    for name, value in (("_translations", {}), ("_settings_path", None), ("_current_lang", "de")):
        monkeypatch.setattr(i18n, name, value)
    i18n.init(tmp_path)
    return QApplication.instance() or QApplication([])


def _rune(rune_id, set_id, slot, speed):
    return Rune(rune_id=rune_id, slot_no=slot, set_id=set_id, rank=5, rune_class=6, upgrade_curr=15, pri_eff=(4, 63),
                prefix_eff=(0, 0), sec_eff=[(8, speed, 0, 0)], occupied_type=0, occupied_id=0)


def _account():
    # two Violent runes on slot 2, one on slot 4, one Will rune that is the best of all
    runes = [_rune(1, 13, 2, 10), _rune(2, 13, 2, 20), _rune(3, 13, 4, 15), _rune(4, 15, 2, 30)]
    units = {uid: Unit(uid, 30000 + uid, uid, 40, 5 + uid % 2, 700, 700, 700, 100, 15, 0, 15, 50) for uid in (1, 2)}
    return AccountData(units_by_id=units, runes=runes, artifacts=[
        Artifact(9, 0, 1, 1, 1, 5, 15, 5, (100, 1500), [[300, 5, 1], [301, 5, 1], [302, 5, 1], [303, 5, 1]])])


def test_the_main_window_module_loads():
    import desktop_app.ui.main_window  # noqa: F401  no other test does


def test_fastest_builds_fill_both_sets_and_share_no_rune():
    swift, violent, will = 3, 13, 15
    speed = lambda build: sum(map(rune_spd, build.values()))  # noqa: E731
    runes = ([_rune(slot, swift, slot, 10 + slot) for slot in range(1, 7)] + [_rune(10 + slot, violent, slot, 20) for slot in range(1, 7)]
             + [_rune(20 + slot, will, slot, 12) for slot in range(1, 7)])
    broken = fastest_builds(runes, swift)[0]
    assert {slot: rune.set_id for slot, rune in broken.items()} == {1: violent, 2: violent, 3: swift, 4: swift, 5: swift, 6: swift}
    assert speed(broken) == 20 + 20 + 13 + 14 + 15 + 16
    first, *more = fastest_builds(runes, swift, will, 3)
    assert sorted(rune.set_id for rune in first.values()) == [swift] * 4 + [will] * 2 and speed(first) == 12 + 12 + 13 + 14 + 15 + 16
    assert more == []  # two swift runes are left

    slower = [_rune(100 + rune.rune_id, rune.set_id, rune.slot_no, rune.sec_eff[0][1] - 5) for rune in runes]
    builds = fastest_builds(runes + slower, swift, will, 3)
    ids = [rune.rune_id for build in builds for rune in build.values()]
    assert len(builds) == 3 and len(set(ids)) == 18 and builds[0] == first
    assert [speed(build) for build in builds] == sorted(map(speed, builds), reverse=True)
    assert fastest_builds(runes[3:], swift) == [] == fastest_builds([], swift)  # three are not a set
    main = Rune(1, 2, swift, 5, 6, 15, (8, 42), (8, 6), [(8, 5, 0, 4), (4, 9, 0, 0)], 0, 0)
    assert rune_spd(main) == 42 + 6 + 9


def test_set_slot_and_main_stat_filter_the_rune_graphs(app):
    page = OverviewWidget()
    page.resize(1500, 900)
    page.show()
    account = _account()
    account.runes[2] = replace(account.runes[2], pri_eff=(8, 42))
    page.set_data(account)
    app.processEvents()
    grid, choice, graph = page._grid, page._filter, page._histogram

    def shown():
        ids = [row[0].rune_id for _eff, row in page._rune_curves._view._entries[0][2]]
        assert sum(graph.counts) == len(ids)
        return ids

    def click(set_id, slot):
        row = grid.sets.index(set_id) if set_id else -1
        QTest.mouseClick(grid, Qt.LeftButton, pos=grid._rect(row, slot).center().toPoint())

    everything = shown()
    assert sorted(everything) == [1, 2, 3, 4] and grid.sets == [13, 15] and choice.reset.isHidden()
    steps = len(graph.counts)
    click(13, 0)
    assert sorted(shown()) == [1, 2, 3] and choice.sets.currentData() == 13 and page._rune_curves.sub.text() == "Violent"
    assert len(graph.counts) == steps  # the axis stays
    click(13, 2)
    assert shown() == [2, 1] and choice.slots[2].isChecked()
    click(13, 2)
    assert shown() == everything  # the same cell again lets go
    click(0, 2)
    assert sorted(shown()) == [1, 2, 4] and grid.selection == (0, 2)

    click(15, 4)
    assert grid.selection == (0, 2)  # no such rune, nothing to see there
    choice.sets.setCurrentIndex(choice.sets.findData(15))
    choice.slots[4].click()
    assert shown() == [] and page._rune_average.text() == ""  # the filter gets there all the same
    choice.slots[4].click()
    choice.sets.setCurrentIndex(choice.sets.findData(13))
    choice.mains.setCurrentIndex(choice.mains.findData(8))
    assert shown() == [3] and grid.selection == (13, 0)
    choice.slots[2].click()
    assert shown() == [2, 1] and choice.mains.currentData() == 0  # nobody has SPD there in this account
    choice.reset.click()
    assert shown() == everything and choice.reset.isHidden()
    page.deleteLater()


def test_start_page_without_account_and_with_an_empty_one(app):
    page = OverviewWidget()
    page.set_data(None)
    assert page._views.currentIndex() == 0
    page.set_data(AccountData())
    assert page._views.currentIndex() == 1 and page._rune_average.text() == ""
    page.set_data(_account())
    assert page._rune_average.text().startswith("Ø") and page._artifact_average.text().startswith("Ø")
    assert page._fastest._builds == {}  # no set can be completed
    texts = " ".join(label.text() + label.toolTip() for label in page.findChildren(QLabel))
    assert "overview." not in texts and "{" not in texts  # no text key without its text


def test_the_star_shows_the_chosen_build(app):
    page = OverviewWidget()
    page.set_data(AccountData(runes=[_rune(100 * n + 10 * set_id + slot, set_id, slot, speed - n)
                                     for set_id, speed in ((13, 26), (15, 20)) for slot in range(1, 7) for n in (0, 1)]))
    fastest = page._fastest
    values = [value.text() for value in fastest._values.values()]
    assert values == ["+156", f"+{4 * 26 + 2 * 20}", "–", "–", "–", "–", "–"]  # Vio Broken, Vio Will, nothing for the rest
    assert {rune.set_id for rune in fastest.star._runes.values()} == {13} and ">18 Runen<" in fastest._subs.text()
    fastest._group.button(1).click()
    first = {rune.rune_id for rune in fastest.star._runes.values()}
    assert sorted(rune.set_id for rune in fastest.star._runes.values()) == [13] * 4 + [15] * 2
    fastest._group.button(21).click()  # second of the top three
    second = {rune.rune_id for rune in fastest.star._runes.values()}
    assert len(second) == 6 and not first & second
    assert not fastest._group.button(2).isEnabled()
    page.set_data(AccountData())
    assert fastest.star._runes == {}


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    monkeypatch.setattr(license_service, "_load_local_license_data",
                        lambda: {"key": "SWOT-1234567890", "license_type": "full"})
    monkeypatch.setattr(license_service, "has_full_access_cached", lambda: True)
    monkeypatch.setattr(license_service, "load_consent", lambda: {})
    win = QMainWindow()
    win.tab_settings = QWidget(win)
    win.config_dir = tmp_path
    win.account = object()
    win.account_persistence = SimpleNamespace(
        data_dir=tmp_path, load_meta=lambda: {"source_name": "a.json", "imported_at": "2026-12-13T09:20:00"})
    for name in ("import_json", "clear_snapshot", "activate_license", "release_mobile_device", "delete_cloud_data",
                 "reset_presets", "clear_optimizations", "clear_teams", "check_update"):
        setattr(win, f"_on_settings_{name}", lambda: None)
    win._retranslate_ui = lambda: settings.retranslate_settings(win)
    win._on_settings_language_changed = lambda index: settings.on_settings_language_changed(win, index)
    settings.init_settings_ui(win)
    return win


def _saved(window):
    return json.loads((window.config_dir / "app_settings.json").read_text(encoding="utf-8"))


def test_excluded_sets_are_saved_at_once_and_used_by_the_optimizer(window):
    window.picker_settings_broken_sets.toggle(13)
    window.picker_settings_broken_sets.toggle(15)
    assert settings.broken_slot_excluded_set_ids(window) == {13, 15}
    window.picker_settings_broken_sets.toggle(13)
    assert _saved(window)["broken_slot_excluded_set_ids"] == [15]


def test_a_click_on_the_row_flips_its_switch(window):
    row = window.chk_settings_extra_info.parentWidget()
    assert not window.chk_settings_extra_info.isChecked()
    QTest.mouseClick(row, Qt.LeftButton, pos=row.title.geometry().center())
    assert window.chk_settings_extra_info.isChecked() and settings.ui_show_extra_info_enabled(window)


def test_community_trends_are_off_without_cloud_learning(window):
    trends = window.rows_settings_trends
    window.chk_settings_cloud_learning.setChecked(False)
    assert not any(row.isEnabled() for row in trends)
    assert trends[0].hint.text() == i18n.tr("settings.community_trends_requires_cloud")
    window.chk_settings_cloud_learning.setChecked(True)
    assert all(row.isEnabled() for row in trends)
    window.choice_settings_community_set_limit.setCurrentIndex(0)
    assert _saved(window)["community_trends_set_combo_limit_full"] == 1


def test_every_text_follows_the_language(window):
    def texts():
        return [setter.__self__.text() for setter, _key in window._settings_texts
                if getattr(setter, "__name__", "") == "setText"]

    before = texts()
    choice = window.choice_settings_language
    choice.setCurrentIndex(choice.findData("en"))
    assert _saved(window)["language"] == "en"
    assert texts() == [i18n.tr(key) for setter, key in window._settings_texts
                       if getattr(setter, "__name__", "") == "setText"] != before
    assert window.row_settings_import.hint.text() == "a.json · 13.12.2026 09:20"
    assert "1234" not in window.btn_settings_license_key.text()[5:]


def test_lists_keep_their_text_size_when_windows_changes_its_theme(app):
    before = app.styleSheet(), app.font(), app.palette()
    try:
        apply_dark_palette(app)
        view = QListWidget()
        QApplication.setFont(QFont("Segoe UI", 9), "QAbstractItemView")  # what Windows does on a theme change
        view.ensurePolished()
        assert view.font().pointSizeF() >= 12
    finally:
        app.setStyleSheet(before[0])
        app.setFont(before[1])
        app.setPalette(before[2])
