"""Start page and settings page."""
import json
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QListWidget, QMainWindow, QWidget

from desktop_app import i18n
from desktop_app.domain.models import AccountData, Artifact, Rune, Unit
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


def test_choosing_a_rune_set_also_filters_the_curve(app):
    page = OverviewWidget()
    page.set_data(_account())
    curve = lambda: [row[0].rune_id for _eff, row in page._rune_curves._view._entries[0][2]]  # noqa: E731
    assert curve() == [4, 2, 3, 1]  # best first
    assert [row[1:3] for row in page._sets._bars.rows] == [("Violent", 3), ("Will", 1)]
    page._sets._drill(0)
    assert curve() == [2, 3, 1]
    page._sets._drill(0)
    assert curve() == [2, 1] and "Violent" in page._rune_curves._title.text()
    page._sets._back.click()
    page._sets._back.click()
    assert curve() == [4, 2, 3, 1]


def test_start_page_without_account_and_with_an_empty_one(app):
    page = OverviewWidget()
    page.set_data(None)
    assert page._views.currentIndex() == 0
    page.set_data(AccountData())
    assert page._views.currentIndex() == 1 and page._best.value.text() == "–"
    page.set_data(_account())
    assert page._best.value.text() == "Will" and page._units.value.text() == "2"
    assert "Will" in page._best.toolTip() and "overview." not in page._best.toolTip()  # no text key without its text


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
