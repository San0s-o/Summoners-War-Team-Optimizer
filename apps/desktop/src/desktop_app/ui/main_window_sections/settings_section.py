from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QSize, QThreadPool, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from desktop_app.i18n import tr
from desktop_app.ui.dpi import dp
from desktop_app.ui.catalog_sync import CatalogSync
from desktop_app.ui import theme as _theme
from desktop_app.ui.toast import show_toast
from desktop_app.ui.main_window_sections.off_optimizer_actions import clear_result_preview
from desktop_app.ui.siege_cards_widget import _ASSETS, _rune_set_icon_cached
from desktop_app.ui.widgets.def_board import ToggleSwitch, pill_style
from desktop_app.ui.widgets.picker_field import PickerField
from desktop_app.ui.widgets.unit_build_editor_widget import SET_GROUPS, SegmentedChoice
from desktop_app.domain.presets import SET_NAMES


_ABOUT_CREATOR = "San0s"
_ABOUT_DISCORD = "san0s"
_CLOUD_OPTIN_KEY = "cloud_learning_enabled_full"
_DESKTOP_MOBILE_SYNC_OPTIN_KEY = "desktop_mobile_sync_enabled_full"
_COMMUNITY_BUILD_TRENDS_KEY = "community_build_trends_enabled_full"
_COMMUNITY_SET_LIMIT_KEY = "community_trends_set_combo_limit_full"
_COMMUNITY_MAINSTAT_LIMIT_KEY = "community_trends_mainstat_limit_full"
_COMMUNITY_ART_SUBSTAT_LIMIT_KEY = "community_trends_artifact_substat_limit_full"
_UI_EXTRA_INFO_KEY = "ui_show_extra_info"
_BROKEN_SET_EXCLUDE_IDS_KEY = "broken_slot_excluded_set_ids"


def _open_discord_dm(window) -> None:
    # Direct username-based DM deep links are not supported; open Discord DM view as best effort.
    opened = QDesktopServices.openUrl(QUrl("discord://-/channels/@me"))
    if not opened:
        opened = QDesktopServices.openUrl(QUrl("https://discord.com/channels/@me"))
    if opened:
        window.statusBar().showMessage(tr("settings.discord_opened", handle=_ABOUT_DISCORD), 6000)
        show_toast(window, tr("settings.discord_opened", handle=_ABOUT_DISCORD), "success")
    else:
        window.statusBar().showMessage(tr("settings.discord_open_failed", handle=_ABOUT_DISCORD), 6000)
        show_toast(window, tr("settings.discord_open_failed", handle=_ABOUT_DISCORD), "error")


def _open_bug_report_dialog(window) -> None:
    from urllib.parse import quote
    from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextEdit, QLabel, QVBoxLayout

    dlg = QDialog(window)
    dlg.setWindowTitle(tr("settings.bug_report_title"))
    dlg.setMinimumWidth(dp(420))
    layout = QVBoxLayout(dlg)
    lbl = QLabel(tr("settings.bug_report_hint"))
    lbl.setWordWrap(True)
    layout.addWidget(lbl)
    text_edit = QTextEdit()
    text_edit.setMinimumHeight(dp(100))
    layout.addWidget(text_edit)
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Ok).setText(tr("settings.bug_report_open"))
    buttons.button(QDialogButtonBox.Cancel).setText(tr("btn.cancel"))
    buttons.accepted.connect(dlg.accept)
    buttons.rejected.connect(dlg.reject)
    layout.addWidget(buttons)
    if dlg.exec() == QDialog.Accepted:
        body = text_edit.toPlainText().strip()
        if body:
            encoded = quote(body)
            url = f"https://github.com/San0s-o/Summoners-War-Team-Optimizer/issues/new?labels=bug&title=Bug+Report&body={encoded}"
            QDesktopServices.openUrl(QUrl(url))


def _on_open_privacy_policy() -> None:
    from desktop_app.ui.dialogs.consent_dialog import open_privacy_policy
    open_privacy_policy()


def _settings_path(window) -> Path:
    return Path(window.config_dir) / "app_settings.json"


def _load_app_settings(window) -> dict:
    path = _settings_path(window)
    if not path.exists():
        return {}
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        if isinstance(data, dict):
            return dict(data)
    except Exception:
        return {}
    return {}


def _save_app_settings(window, updates: dict) -> None:
    data = _load_app_settings(window)
    data.update(dict(updates or {}))
    path = _settings_path(window)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _cloud_learning_optin(window) -> bool:
    data = _load_app_settings(window)
    return bool(data.get(_CLOUD_OPTIN_KEY, True))


def _set_cloud_learning_optin(window, enabled: bool) -> None:
    _save_app_settings(window, {_CLOUD_OPTIN_KEY: bool(enabled)})


def _desktop_mobile_sync_optin(window) -> bool:
    data = _load_app_settings(window)
    return bool(data.get(_DESKTOP_MOBILE_SYNC_OPTIN_KEY, False))


def _set_desktop_mobile_sync_optin(window, enabled: bool) -> None:
    _save_app_settings(window, {_DESKTOP_MOBILE_SYNC_OPTIN_KEY: bool(enabled)})


def _community_build_trends_optin(window) -> bool:
    data = _load_app_settings(window)
    return bool(data.get(_COMMUNITY_BUILD_TRENDS_KEY, True))


def _set_community_build_trends_optin(window, enabled: bool) -> None:
    _save_app_settings(window, {_COMMUNITY_BUILD_TRENDS_KEY: bool(enabled)})


def _clamp_top_n_limit(value: object, default: int = 3) -> int:
    try:
        raw = int(value or default)
    except Exception:
        raw = int(default)
    return max(1, min(3, int(raw)))


def _community_set_limit(window) -> int:
    data = _load_app_settings(window)
    return _clamp_top_n_limit(data.get(_COMMUNITY_SET_LIMIT_KEY, 3), default=3)


def _set_community_set_limit(window, value: int) -> None:
    _save_app_settings(window, {_COMMUNITY_SET_LIMIT_KEY: _clamp_top_n_limit(value, default=3)})


def _community_mainstat_limit(window) -> int:
    data = _load_app_settings(window)
    return _clamp_top_n_limit(data.get(_COMMUNITY_MAINSTAT_LIMIT_KEY, 3), default=3)


def _set_community_mainstat_limit(window, value: int) -> None:
    _save_app_settings(window, {_COMMUNITY_MAINSTAT_LIMIT_KEY: _clamp_top_n_limit(value, default=3)})


def _community_artifact_substat_limit(window) -> int:
    data = _load_app_settings(window)
    try:
        raw = int(data.get(_COMMUNITY_ART_SUBSTAT_LIMIT_KEY, 2) or 2)
    except Exception:
        raw = 2
    return max(1, min(2, int(raw)))


def _set_community_artifact_substat_limit(window, value: int) -> None:
    try:
        raw = int(value or 2)
    except Exception:
        raw = 2
    _save_app_settings(window, {_COMMUNITY_ART_SUBSTAT_LIMIT_KEY: max(1, min(2, int(raw)))})


def _mask_license_key(key: str) -> str:
    key = str(key or "").strip()
    if len(key) > 9:
        return key[:5] + "****" + key[-4:]
    return key


def _on_settings_license_key_clicked(window) -> None:
    key = str(getattr(window, "_settings_license_key_full", "") or "").strip()
    if not key:
        return
    QGuiApplication.clipboard().setText(key)
    msg = tr("settings.license_key_copied")
    window.row_settings_activate.set_hint(msg)
    window.statusBar().showMessage(msg, 4000)
    show_toast(window, msg, "success")


def ui_show_extra_info_enabled(window) -> bool:
    data = _load_app_settings(window)
    return bool(data.get(_UI_EXTRA_INFO_KEY, False))


def _set_ui_show_extra_info(window, enabled: bool) -> None:
    _save_app_settings(window, {_UI_EXTRA_INFO_KEY: bool(enabled)})


def _broken_slot_excluded_set_ids(window) -> set[int]:
    data = _load_app_settings(window)
    raw = data.get(_BROKEN_SET_EXCLUDE_IDS_KEY, [])
    out: set[int] = set()
    if isinstance(raw, list):
        for item in raw:
            try:
                sid = int(item or 0)
            except Exception:
                sid = 0
            if sid > 0 and int(sid) in SET_NAMES:
                out.add(int(sid))
    return out


def _set_broken_slot_excluded_set_ids(window, set_ids: set[int]) -> None:
    ids = sorted([int(sid) for sid in (set_ids or set()) if int(sid) > 0 and int(sid) in SET_NAMES])
    _save_app_settings(window, {_BROKEN_SET_EXCLUDE_IDS_KEY: ids})


def broken_slot_excluded_set_ids(window) -> set[int]:
    return set(_broken_slot_excluded_set_ids(window))


# ================================================================
# Building blocks
# ================================================================

def _page_style() -> str:
    c = _theme.C
    return (
        f"QFrame#settingsCard {{ background: {c['bg_mid']}; border: 1px solid {c['border']}; border-radius: {dp(13)}px; }}"
        f"QFrame#settingsRow {{ background: transparent; border: none; border-top: 1px solid {c['border']}; }}"
        "QFrame#settingsRow[first=\"true\"] { border-top: none; }"
        "QLabel { background: transparent; border: none; }"
        "QLabel#settingsTitle { font-size: 13pt; font-weight: 700; }"
        "QLabel#rowTitle { font-weight: 600; }"
        f"QLabel#rowTitle:disabled, QLabel#rowHint:disabled {{ color: {c['text_disabled']}; }}"
        f"QLabel#rowHint {{ color: {c['text_dim']}; font-size: 10.5pt; }}"
        f"QPushButton[rowButton=\"true\"] {{ padding: {dp(3)}px {dp(12)}px; min-height: {dp(24)}px; }}"
        f"QFrame#settingsRow QLineEdit {{ padding: {dp(3)}px {dp(10)}px; min-height: {dp(24)}px; }}"
        f"QPushButton[rowButton=\"true\"][danger=\"true\"] {{ border-color: {c['border']}; }}"
    )


class _Page(QWidget):
    """Two columns of cards; without room for two they stand below each other."""

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        wide = self.width() >= dp(1150)
        self.layout().setDirection(QBoxLayout.LeftToRight if wide else QBoxLayout.TopToBottom)


class _Row(QFrame):
    """One setting: name and short hint on the left, controls on the right. A click anywhere flips its switch."""

    def __init__(self, *controls: QWidget):
        super().__init__()
        self.setObjectName("settingsRow")
        self.controls = controls
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(0, dp(9), 0, dp(9))
        self.body.setSpacing(dp(8))
        line = QHBoxLayout()
        line.setSpacing(dp(8))
        self.body.addLayout(line)
        texts = QVBoxLayout()
        texts.setSpacing(dp(1))
        self.title, self.hint = QLabel(), QLabel()
        self.title.setObjectName("rowTitle")
        self.hint.setObjectName("rowHint")
        self.hint.setWordWrap(True)
        self.hint.hide()
        texts.addWidget(self.title)
        texts.addWidget(self.hint)
        line.addLayout(texts, 1)
        for control in controls:
            line.addWidget(control, 0, Qt.AlignVCenter)
        self._switch = next((control for control in controls if isinstance(control, ToggleSwitch)), None)
        if self._switch is not None:
            self.setCursor(Qt.PointingHandCursor)

    def set_title(self, text: str) -> None:
        self.title.setText(text)
        for control in self.controls:
            if not isinstance(control, QPushButton):
                control.setAccessibleName(text)

    def set_hint(self, text: str) -> None:
        self.hint.setText(text)
        self.hint.setVisible(bool(text))

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if (self._switch is not None and self._switch.isEnabled() and event.button() == Qt.LeftButton
                and self.rect().contains(event.position().toPoint())):
            self._switch.click()


def _text(window, setter: Callable[[str], None], key: str) -> None:
    """Show a text now and again after every language change."""
    setter(tr(key))
    window._settings_texts.append((setter, key))


def _card(window, title_key: str) -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("settingsCard")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(dp(16), dp(12), dp(16), dp(6))
    lay.setSpacing(0)
    title = QLabel()
    title.setObjectName("settingsTitle")
    _text(window, title.setText, title_key)
    lay.addWidget(title)
    return card, lay


def _row(window, card: QVBoxLayout, title_key: str, *controls: QWidget, hint_key: str = "") -> _Row:
    row = _Row(*controls)
    row.setProperty("first", card.count() == 1)  # only the card title above it
    if title_key:
        _text(window, row.set_title, title_key)
    if hint_key:
        _text(window, row.set_hint, hint_key)
    card.addWidget(row)
    return row


def _button(window, key: str, on_click: Callable[[], None], danger: bool = False) -> QPushButton:
    button = QPushButton()
    button.setProperty("rowButton", True)
    button.setProperty("danger", danger)
    button.clicked.connect(lambda _checked=False: on_click())
    if key:
        _text(window, button.setText, key)
    return button


def _switch(checked: bool, on_toggled: Callable[[bool], None]) -> ToggleSwitch:
    switch = ToggleSwitch()
    switch.setChecked(checked)
    switch.toggled.connect(on_toggled)
    return switch


def _set_silently(widget: QWidget, setter: Callable, value) -> None:
    widget.blockSignals(True)
    setter(value)
    widget.blockSignals(False)


# ================================================================
# Cards
# ================================================================

def _build_settings_account(window) -> QFrame:
    card, rows = _card(window, "settings.group_account")

    window.btn_settings_import = _button(window, "settings.btn_import", window._on_settings_import_json)
    window.btn_settings_clear_snapshot = _button(
        window, "settings.btn_clear_snapshot", window._on_settings_clear_snapshot, danger=True)
    window.row_settings_import = _row(
        window, rows, "settings.import", window.btn_settings_clear_snapshot, window.btn_settings_import)

    window.btn_settings_license_key = _button(window, "", lambda: _on_settings_license_key_clicked(window))
    _text(window, window.btn_settings_license_key.setToolTip, "settings.license_key_click_hint")
    window.lbl_settings_license_type = QLabel()
    window.row_settings_license = _row(
        window, rows, "settings.license", window.btn_settings_license_key, window.lbl_settings_license_type)

    window.edit_settings_license_key = QLineEdit()
    window.edit_settings_license_key.setPlaceholderText("SWTO-...")
    window.edit_settings_license_key.setMinimumWidth(dp(240))
    window.edit_settings_license_key.returnPressed.connect(window._on_settings_activate_license)
    window.btn_settings_activate = _button(window, "btn.activate", window._on_settings_activate_license)
    window.row_settings_activate = _row(
        window, rows, "settings.new_key", window.edit_settings_license_key, window.btn_settings_activate)
    return card


def _build_settings_appearance(window) -> QFrame:
    import desktop_app.i18n as i18n

    card, rows = _card(window, "settings.group_appearance")
    window.choice_settings_language = SegmentedChoice(
        [(name, code) for code, name in i18n.available_languages().items()])
    window.choice_settings_language.setCurrentIndex(window.choice_settings_language.findData(i18n.get_language()))
    window.choice_settings_language.currentIndexChanged.connect(window._on_settings_language_changed)
    _row(window, rows, "settings.label_language", window.choice_settings_language)
    window.chk_settings_extra_info = _switch(
        ui_show_extra_info_enabled(window), lambda checked: on_settings_extra_info_toggled(window, checked))
    _row(window, rows, "settings.extra_info_optin", window.chk_settings_extra_info, hint_key="settings.extra_info_hint")
    return card


def _build_settings_cloud(window) -> QFrame:
    window.grp_settings_cloud, rows = _card(window, "settings.group_cloud")
    saved = _load_app_settings(window)

    window.chk_settings_cloud_learning = _switch(
        _cloud_learning_optin(window), lambda checked: on_settings_cloud_learning_toggled(window, checked))
    _row(window, rows, "settings.cloud_learning_optin", window.chk_settings_cloud_learning,
         hint_key="settings.cloud_learning_optin_hint")

    window.chk_settings_community_trends = _switch(
        _community_build_trends_optin(window), lambda checked: on_settings_community_trends_toggled(window, checked))
    window.rows_settings_trends = [
        _row(window, rows, "settings.community_trends_optin", window.chk_settings_community_trends)]
    for attr, limit, highest, on_changed in (
        ("set_limit", _community_set_limit(window), 3, on_settings_community_set_limit_changed),
        ("mainstat_limit", _community_mainstat_limit(window), 3, on_settings_community_mainstat_limit_changed),
        ("art_substat_limit", _community_artifact_substat_limit(window), 2,
         on_settings_community_art_substat_limit_changed),
    ):
        choice = SegmentedChoice([(f"Top {n}", n) for n in range(1, highest + 1)])
        choice.setCurrentIndex(choice.findData(limit))
        choice.currentIndexChanged.connect(lambda _index, changed=on_changed: changed(window))
        setattr(window, f"choice_settings_community_{attr}", choice)
        row = _row(window, rows, f"settings.community_{attr}_label", choice)
        row.setProperty("first", True)  # belongs to the switch above, no line between them
        row.body.setContentsMargins(dp(16), 0, 0, dp(9))
        _text(window, row.setToolTip, "settings.community_limits_hint")
        window.rows_settings_trends.append(row)

    for name, hint_key in (("share_rune_stats", "settings.share_stats_hint"), ("share_artifact_stats", "")):
        switch = _switch(bool(saved.get(name, False)),
                         lambda checked, setting=name: _save_app_settings(window, {setting: checked}))
        setattr(window, f"chk_settings_{name}", switch)
        _row(window, rows, f"settings.{name}", switch, hint_key=hint_key)

    window.btn_settings_release_mobile_device = _button(
        window, "settings.btn_release_mobile_device", window._on_settings_release_mobile_device)
    window.chk_settings_desktop_mobile_sync = _switch(
        _desktop_mobile_sync_optin(window), lambda checked: on_settings_desktop_mobile_sync_toggled(window, checked))
    _row(window, rows, "settings.desktop_mobile_sync_optin", window.btn_settings_release_mobile_device,
         window.chk_settings_desktop_mobile_sync, hint_key="settings.desktop_mobile_sync_optin_hint")

    window.btn_settings_delete_cloud_data = _button(
        window, "settings.btn_delete_cloud_data", window._on_settings_delete_cloud_data, danger=True)
    _row(window, rows, "settings.cloud_data", window.btn_settings_delete_cloud_data)
    return window.grp_settings_cloud


def _build_settings_optimizer(window) -> QFrame:
    card, rows = _card(window, "settings.group_optimizer")
    four, two = SET_GROUPS
    picker = PickerField("Sets", (four, (*two, 25)), SET_NAMES.__getitem__,
                         icon=lambda sid: _rune_set_icon_cached(str(_ASSETS), sid), empty_key="ui.none")
    picker.set_checked(_broken_slot_excluded_set_ids(window))
    picker.selection_changed.connect(lambda: on_settings_broken_sets_changed(window))
    window.picker_settings_broken_sets = picker
    row = _row(window, rows, "settings.broken_set_exclude_label", hint_key="settings.broken_set_exclude_hint")
    row.body.addWidget(picker)
    return card


def _build_settings_data(window) -> QFrame:
    from desktop_app.services.license_service import load_consent

    card, rows = _card(window, "settings.group_data")
    window.chk_settings_consent_stats = _switch(
        bool(load_consent().get("consent_given", False)),
        lambda checked: on_settings_consent_stats_toggled(window, checked))
    _row(window, rows, "settings.consent_stats_label", window.chk_settings_consent_stats,
         hint_key="settings.consent_stats_hint")
    _row(window, rows, "settings.export_title",
         _button(window, "settings.consent_clear_stats", lambda: on_settings_clear_stats(window), danger=True),
         _button(window, "settings.download", lambda: on_settings_export_my_data(window)))
    _row(window, rows, "settings.privacy",
         _button(window, "settings.consent_show_dialog", lambda: on_settings_show_consent_dialog(window)),
         _button(window, "settings.about_privacy_policy", _on_open_privacy_policy))
    _row(window, rows, "settings.clear_local",
         _button(window, "settings.btn_reset_presets", window._on_settings_reset_presets, danger=True),
         _button(window, "settings.btn_clear_optimizations", window._on_settings_clear_optimizations, danger=True),
         _button(window, "settings.btn_clear_teams", window._on_settings_clear_teams, danger=True))
    return card


def _discord_icon() -> QIcon:
    path = Path(__file__).resolve().parents[2] / "assets" / "discord_icon.svg"
    if not path.exists():
        return QIcon()
    try:
        from PySide6.QtSvg import QSvgRenderer
    except ImportError:
        return QIcon()
    pixmap = QPixmap(dp(36), dp(36))
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(str(path)).render(painter)
    painter.end()
    return QIcon(pixmap)


def _build_settings_about(window) -> QFrame:
    from desktop_app.services.update_service import _load_update_config

    card, rows = _card(window, "settings.group_about")
    window.btn_settings_check_update = _button(
        window, "settings.btn_check_update", window._on_settings_check_update)
    app = _row(window, rows, "", window.btn_settings_check_update)
    app.set_title(f"SW Team Optimizer {_load_update_config().get('app_version', 'dev')}")
    _text(window, lambda text: app.set_hint(text.format(name=_ABOUT_CREATOR)), "settings.about_creator")

    window.catalog_sync = CatalogSync(window)
    window.btn_settings_check_catalog = _button(
        window, "settings.btn_check_catalog", lambda: window.catalog_sync.start(force=True))
    catalog = _row(window, rows, "settings.catalog_title", window.btn_settings_check_catalog)
    window.lbl_settings_catalog_status = catalog.hint
    catalog.hint.show()
    window.catalog_sync.refresh_text()

    discord = _button(window, "", lambda: _open_discord_dm(window))
    discord.setText(f" {_ABOUT_DISCORD}")
    discord.setIcon(_discord_icon())
    discord.setIconSize(QSize(dp(18), dp(18)))
    _text(window, discord.setToolTip, "settings.btn_open_discord_dm")
    _row(window, rows, "settings.contact", discord,
         _button(window, "settings.btn_report_bug", lambda: _open_bug_report_dialog(window)))

    folder = _row(window, rows, "settings.about_data_dir")
    folder.set_hint(str(window.account_persistence.data_dir))
    folder.hint.setTextInteractionFlags(Qt.TextSelectableByMouse)

    legal = _Row()
    legal.title.hide()
    legal.set_hint(" ")
    legal.hint.setTextFormat(Qt.RichText)
    legal.hint.setOpenExternalLinks(True)
    legal.hint.setTextInteractionFlags(Qt.TextBrowserInteraction)
    keys = ("settings.about_open_source", "settings.about_data_sources", "settings.about_com2us")
    _text(window, lambda _first: legal.hint.setText("<br>".join(tr(key) for key in keys)), keys[0])
    rows.addWidget(legal)
    return card


def init_settings_ui(window) -> None:
    window._settings_texts = []  # (setter, key) of every fixed text, for a language change
    window._settings_license_worker = None
    window._settings_cloud_delete_worker = None
    window._settings_release_mobile_worker = None

    page = _Page()
    page.setMaximumWidth(dp(1700))
    page.setStyleSheet(_page_style())
    columns = QBoxLayout(QBoxLayout.LeftToRight, page)
    columns.setContentsMargins(dp(4), dp(4), dp(8), dp(8))
    columns.setSpacing(dp(14))
    for builders in (
        (_build_settings_account, _build_settings_appearance, _build_settings_cloud),
        (_build_settings_optimizer, _build_settings_data, _build_settings_about),
    ):
        col = QVBoxLayout()
        col.setSpacing(dp(14))
        for build in builders:
            col.addWidget(build(window))
        col.addStretch(1)
        columns.addLayout(col, 1)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QScrollArea.NoFrame)
    scroll.setWidget(page)
    tab_layout = QVBoxLayout(window.tab_settings)
    tab_layout.setContentsMargins(0, 0, 0, 0)
    tab_layout.addWidget(scroll)

    refresh_settings_import_status(window)
    refresh_settings_license_status(window)


# ================================================================
# Refresh helpers
# ================================================================

def refresh_settings_import_status(window) -> None:
    if not window.account:
        window.row_settings_import.set_hint(tr("settings.label_no_import"))
        return
    meta = window.account_persistence.load_meta()
    source_name = str(meta.get("source_name", "")).strip() or tr("main.source_unknown")
    imported_at = str(meta.get("imported_at", "")).strip()
    try:
        imported_at = datetime.fromisoformat(imported_at).strftime("%d.%m.%Y %H:%M")
    except ValueError:
        pass
    window.row_settings_import.set_hint(" · ".join(filter(None, (source_name, imported_at))))


def refresh_settings_license_status(window) -> None:
    from desktop_app.services.license_service import _load_local_license_data, _parse_expires_at
    from desktop_app.ui.license_flow import _format_trial_remaining

    c = _theme.C
    local_data = _load_local_license_data()
    key = str(local_data.get("key", "")).strip()
    license_type = str(local_data.get("license_type", "")).strip()
    expires_at = _parse_expires_at(local_data.get("license_expires_at"))
    is_trial = "trial" in license_type.lower()
    is_full = bool(key and license_type) and not is_trial

    if is_trial and expires_at:
        type_text = tr("settings.label_license_type_trial", remaining=_format_trial_remaining(expires_at))
    elif is_trial:
        type_text = tr("license.trial")
    else:
        type_text = tr("settings.label_license_type_full") if license_type else "—"

    window._settings_license_key_full = key
    window.row_settings_license.set_hint("" if key else tr("settings.label_no_license"))
    window.btn_settings_license_key.setText(f"{_mask_license_key(key)}  ⧉")
    window.btn_settings_license_key.setVisible(bool(key))
    window.lbl_settings_license_type.setText(type_text)
    window.lbl_settings_license_type.setStyleSheet(
        "QLabel { " + pill_style(c["orange"] if is_trial else c["green"] if is_full else c["text_dim"]) + " }")
    window.lbl_settings_license_type.setVisible(bool(key))

    window.grp_settings_cloud.setVisible(is_full)
    if not is_full:
        return
    for switch, value in (
        (window.chk_settings_cloud_learning, _cloud_learning_optin(window)),
        (window.chk_settings_desktop_mobile_sync, _desktop_mobile_sync_optin(window)),
        (window.chk_settings_community_trends, _community_build_trends_optin(window)),
    ):
        _set_silently(switch, switch.setChecked, value)
    _refresh_trend_rows(window)
    window.btn_settings_release_mobile_device.setEnabled(window._settings_release_mobile_worker is None)
    window.btn_settings_delete_cloud_data.setEnabled(window._settings_cloud_delete_worker is None)


def _refresh_trend_rows(window) -> None:
    """Community trends need cloud learning; without it the rows are off and say why."""
    enabled = window.chk_settings_cloud_learning.isChecked()
    for row in window.rows_settings_trends:
        row.setEnabled(enabled)
    window.rows_settings_trends[0].set_hint(
        tr("settings.community_trends_optin_hint" if enabled else "settings.community_trends_requires_cloud"))


# ================================================================
# Actions
# ================================================================

def on_settings_cloud_learning_toggled(window, enabled: bool) -> None:
    from desktop_app.services.license_service import has_full_access_cached

    if not has_full_access_cached():
        _set_silently(window.chk_settings_cloud_learning, window.chk_settings_cloud_learning.setChecked, False)
        window.statusBar().showMessage(tr("settings.cloud_learning_optin_unavailable"), 5000)
        return

    _set_cloud_learning_optin(window, bool(enabled))
    _refresh_trend_rows(window)
    if bool(enabled):
        window.statusBar().showMessage(tr("settings.cloud_learning_saved_on"), 4000)
        show_toast(window, tr("settings.cloud_learning_saved_on"), "success")
    else:
        window.statusBar().showMessage(tr("settings.cloud_learning_saved_off"), 4000)
        show_toast(window, tr("settings.cloud_learning_saved_off"), "info")


def on_settings_desktop_mobile_sync_toggled(window, enabled: bool) -> None:
    from desktop_app.services.license_service import has_full_access_cached

    if not has_full_access_cached():
        _set_silently(window.chk_settings_desktop_mobile_sync, window.chk_settings_desktop_mobile_sync.setChecked, False)
        window.statusBar().showMessage(tr("settings.desktop_mobile_sync_optin_unavailable"), 5000)
        return

    _set_desktop_mobile_sync_optin(window, bool(enabled))
    if enabled:
        window.statusBar().showMessage(tr("settings.desktop_mobile_sync_saved_on"), 4000)
        show_toast(window, tr("settings.desktop_mobile_sync_saved_on"), "success")
    else:
        window.statusBar().showMessage(tr("settings.desktop_mobile_sync_saved_off"), 4000)
        show_toast(window, tr("settings.desktop_mobile_sync_saved_off"), "info")


def on_settings_community_trends_toggled(window, enabled: bool) -> None:
    from desktop_app.services.license_service import has_full_access_cached

    if not has_full_access_cached():
        _set_silently(window.chk_settings_community_trends, window.chk_settings_community_trends.setChecked, False)
        window.statusBar().showMessage(tr("settings.community_trends_optin_unavailable"), 5000)
        return
    if not _cloud_learning_optin(window):
        _set_silently(window.chk_settings_community_trends, window.chk_settings_community_trends.setChecked, False)
        window.statusBar().showMessage(tr("settings.community_trends_requires_cloud"), 5000)
        return

    _set_community_build_trends_optin(window, bool(enabled))
    if bool(enabled):
        window.statusBar().showMessage(tr("settings.community_trends_saved_on"), 4000)
        show_toast(window, tr("settings.community_trends_saved_on"), "success")
    else:
        window.statusBar().showMessage(tr("settings.community_trends_saved_off"), 4000)
        show_toast(window, tr("settings.community_trends_saved_off"), "info")


def on_settings_consent_stats_toggled(window, enabled: bool) -> None:
    from desktop_app.services.license_service import save_consent
    save_consent(enabled)
    if enabled:
        window.statusBar().showMessage(tr("settings.consent_saved_on"), 4000)
        show_toast(window, tr("settings.consent_saved_on"), "success")
    else:
        window.statusBar().showMessage(tr("settings.consent_saved_off"), 4000)
        show_toast(window, tr("settings.consent_saved_off"), "info")


def on_settings_export_my_data(window) -> None:
    import time
    from pathlib import Path
    from PySide6.QtWidgets import QFileDialog
    from desktop_app.services.license_service import export_my_data, export_cloud_data

    result = export_my_data()
    if not bool(result.get("ok")):
        msg = str(result.get("message") or tr("settings.export_my_data_fail")).strip()
        show_toast(window, msg, "error")
        window.statusBar().showMessage(msg, 5000)
        return

    cloud = export_cloud_data()

    def _fmt(value: object, fallback: str = "–") -> str:
        if value is None or value == "":
            return fallback
        if isinstance(value, bool):
            return tr("settings.export_yes") if value else tr("settings.export_no")
        return str(value)

    def _fmt_ts(value: object) -> str:
        if value is None or value == "":
            return "–"
        try:
            from datetime import datetime, timezone
            if isinstance(value, (int, float)):
                return datetime.fromtimestamp(int(value), tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            return str(value).replace("T", " ").replace("Z", " UTC")
        except Exception:
            return str(value)

    def _fmt_dict(d: object) -> str:
        if not isinstance(d, dict) or not d:
            return "–"
        return ", ".join(f"{k}: {v}" for k, v in sorted(d.items()))

    def _fmt_range(first: object, last: object) -> str:
        f = _fmt_ts(first)
        l = _fmt_ts(last)
        if f == "–" and l == "–":
            return "–"
        if f == l:
            return f
        return f"{f} → {l}"

    now = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
    sep = "=" * 64

    # Cloud learning section
    if bool(cloud.get("ok")):
        lr_total = cloud.get("learning_runs_total", 0)
        lr_by_kind = cloud.get("learning_runs_by_kind") or {}
        be_total = cloud.get("build_events_total", 0)
        be_by_mode = cloud.get("build_events_by_mode") or {}
        be_units = cloud.get("build_events_distinct_units", 0)
        cloud_lines = [
            f"── {tr('settings.export_section_cloud_lr')} ──────────────────────────",
            f"{tr('settings.export_cloud_lr_total'):<32} {lr_total}",
            f"{tr('settings.export_cloud_lr_by_kind'):<32} {_fmt_dict(lr_by_kind)}",
            f"{tr('settings.export_cloud_lr_range'):<32} {_fmt_range(cloud.get('learning_runs_first'), cloud.get('learning_runs_last'))}",
            "",
            f"── {tr('settings.export_section_cloud_build')} ──────────────────────────",
            f"{tr('settings.export_cloud_build_total'):<32} {be_total}",
            f"{tr('settings.export_cloud_build_by_mode'):<32} {_fmt_dict(be_by_mode)}",
            f"{tr('settings.export_cloud_build_units'):<32} {be_units}",
            f"{tr('settings.export_cloud_build_range'):<32} {_fmt_range(cloud.get('build_events_first'), cloud.get('build_events_last'))}",
            "",
        ]
    else:
        cloud_lines = [
            f"── {tr('settings.export_section_cloud_lr')} ──────────────────────────",
            tr("settings.export_cloud_unavailable"),
            "",
        ]

    lines = [
        sep,
        f"SW Team Optimizer – {tr('settings.export_title')}",
        sep,
        f"{tr('settings.export_generated')}: {now}",
        f"{tr('settings.export_app_id')}: {_fmt(result.get('app_id'))}",
        "",
        f"── {tr('settings.export_section_license')} ──────────────────────────",
        f"{tr('settings.export_license_type'):<32} {_fmt(result.get('license_type'))}",
        f"{tr('settings.export_license_created'):<32} {_fmt_ts(result.get('license_created_at'))}",
        f"{tr('settings.export_license_expires'):<32} {_fmt_ts(result.get('license_expires_at'))}",
        "",
        f"── {tr('settings.export_section_identity')} ──────────────────────────",
        f"{tr('settings.export_ingame_name'):<32} {_fmt(result.get('ingame_name'))}",
        f"{tr('settings.export_wizard_id'):<32} {_fmt(result.get('wizard_id'))}",
        f"{tr('settings.export_machine_fp'):<32} {_fmt(result.get('machine_fingerprint'))} (SHA-256)",
        "",
        f"── {tr('settings.export_section_timestamps')} ──────────────────────────",
        f"{tr('settings.export_activated_at'):<32} {_fmt_ts(result.get('activated_at'))}",
        f"{tr('settings.export_last_seen'):<32} {_fmt_ts(result.get('last_seen'))}",
        "",
        f"── {tr('settings.export_section_stats')} ──────────────────────────",
        f"{tr('settings.export_app_version'):<32} {_fmt(result.get('app_version'))}",
        f"{tr('settings.export_language'):<32} {_fmt(result.get('language'))}",
        "",
        f"── {tr('settings.export_section_consent')} ──────────────────────────",
        f"{tr('settings.export_consent_given'):<32} {_fmt(result.get('consent_given'))}",
        f"{tr('settings.export_consent_at'):<32} {_fmt_ts(result.get('consent_at'))}",
        f"{tr('settings.export_consent_version'):<32} {_fmt(result.get('consent_version'))}",
        "",
        *cloud_lines,
        sep,
    ]
    content = "\n".join(lines)

    default_name = f"SWTO_meine_daten_{time.strftime('%Y%m%d')}.txt"
    path, _ = QFileDialog.getSaveFileName(
        window,
        tr("settings.export_my_data"),
        str(Path.home() / default_name),
        "Text (*.txt)",
    )
    if not path:
        return

    try:
        Path(path).write_text(content, encoding="utf-8")
        show_toast(window, tr("settings.export_my_data_ok"), "success")
        window.statusBar().showMessage(tr("settings.export_my_data_ok"), 4000)
    except Exception as exc:
        msg = tr("settings.export_my_data_fail") + f" ({exc})"
        show_toast(window, msg, "error")
        window.statusBar().showMessage(msg, 5000)


def on_settings_clear_stats(window) -> None:
    from desktop_app.services.license_service import delete_stats_data
    result = delete_stats_data()
    if bool(result.get("ok")):
        show_toast(window, tr("settings.consent_clear_stats_ok"), "success")
        window.statusBar().showMessage(tr("settings.consent_clear_stats_ok"), 4000)
    else:
        msg = str(result.get("message") or tr("settings.consent_clear_stats_fail")).strip()
        show_toast(window, msg, "error")
        window.statusBar().showMessage(msg, 5000)


def on_settings_show_consent_dialog(window) -> None:
    from desktop_app.services.license_service import load_consent
    from desktop_app.ui.dialogs.consent_dialog import ConsentDialog
    dlg = ConsentDialog(parent=window)
    dlg.exec()
    # Sync checkbox to whatever the user chose in the dialog
    consent = load_consent()
    _set_silently(window.chk_settings_consent_stats, window.chk_settings_consent_stats.setChecked, bool(consent.get("consent_given", False)))


def on_settings_community_set_limit_changed(window) -> None:
    from desktop_app.services.license_service import has_full_access_cached

    if not has_full_access_cached():
        return
    value = _clamp_top_n_limit(window.choice_settings_community_set_limit.currentData(), default=3)
    _set_community_set_limit(window, int(value))
    window.statusBar().showMessage(tr("settings.community_set_limit_saved", n=int(value)), 4000)


def on_settings_community_mainstat_limit_changed(window) -> None:
    from desktop_app.services.license_service import has_full_access_cached

    if not has_full_access_cached():
        return
    value = _clamp_top_n_limit(window.choice_settings_community_mainstat_limit.currentData(), default=3)
    _set_community_mainstat_limit(window, int(value))
    window.statusBar().showMessage(tr("settings.community_mainstat_limit_saved", n=int(value)), 4000)


def on_settings_community_art_substat_limit_changed(window) -> None:
    from desktop_app.services.license_service import has_full_access_cached

    if not has_full_access_cached():
        return
    try:
        value = int(window.choice_settings_community_art_substat_limit.currentData() or 2)
    except Exception:
        value = 2
    value = max(1, min(2, int(value)))
    _set_community_artifact_substat_limit(window, int(value))
    window.statusBar().showMessage(tr("settings.community_art_substat_limit_saved", n=int(value)), 4000)


def on_settings_import_json(window) -> None:
    window.on_import()


def on_settings_clear_snapshot(window) -> None:
    reply = QMessageBox.question(
        window,
        tr("settings.confirm_title"),
        tr("settings.confirm_clear_snapshot"),
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    if reply != QMessageBox.Yes:
        return
    window.account_persistence.clear()
    inbox_cleared = window.account_import.clear_inbox()
    window.account = None
    window._unit_dropdowns_populated = False
    window._populated_unit_combo_ids = set()
    window._icon_cache = {}
    window._unit_combo_models = {}
    window._unit_combo_index_by_uid = {}
    window._unit_text_cache_by_uid = {}
    window._lazy_view_dirty = {}
    window._off_optimizer_state_restore_pending = False
    window._set_workspace_account_source(None)
    window.overview_widget.set_data(None)
    window.siege_cards.show_empty(tr("card.import_account"))
    window.rta_overview.set_context(None, window.monster_db, window.assets_dir)
    for mode in ("siege", "wgb", "rta", "off_optimizer"):
        window._on_saved_opt_changed(mode)
    clear_result_preview(window)
    window.lbl_off_optimizer_validate.setText("—")
    window.btn_edit_presets_off_optimizer.setEnabled(False)
    window.btn_optimize_off_optimizer.setEnabled(False)
    if hasattr(window, "monster_collection_widget"):
        window.monster_collection_widget.set_context(None, window.monster_db, window.assets_dir)
    refresh_settings_import_status(window)
    message = tr("settings.data_cleared", name="Account Snapshot") if inbox_cleared else tr("settings.inbox_clear_failed")
    window.statusBar().showMessage(message, 5000)


def on_settings_activate_license(window) -> None:
    key = window.edit_settings_license_key.text().strip()
    if not key:
        window.row_settings_activate.set_hint(tr("lic.no_key"))
        return

    if window._settings_license_worker is not None:
        return

    window.row_settings_activate.set_hint(tr("license.validating"))
    window.btn_settings_activate.setEnabled(False)

    from desktop_app.services.license_service import LicenseValidation, save_license_key, validate_license_key
    from desktop_app.ui.async_worker import _TaskWorker

    worker = _TaskWorker(validate_license_key, key)
    window._settings_license_worker = worker

    def _on_finished(result_obj: object) -> None:
        window._settings_license_worker = None
        window.btn_settings_activate.setEnabled(True)
        if not isinstance(result_obj, LicenseValidation):
            window.row_settings_activate.set_hint(tr("lic.check_failed"))
            return
        if result_obj.valid:
            save_license_key(key)
            window.row_settings_activate.set_hint(tr("settings.license_activated"))
            from desktop_app.ui.license_flow import _apply_license_title
            _apply_license_title(window, result_obj)
            refresh_settings_license_status(window)
        else:
            window.row_settings_activate.set_hint(
                tr("settings.license_activation_failed", message=result_obj.message)
            )

    def _on_failed(detail: str) -> None:
        window._settings_license_worker = None
        window.btn_settings_activate.setEnabled(True)
        window.row_settings_activate.set_hint(tr("lic.check_failed"))

    worker.signals.finished.connect(_on_finished)
    worker.signals.failed.connect(_on_failed)
    QThreadPool.globalInstance().start(worker)


def on_settings_delete_cloud_data(window) -> None:
    from desktop_app.services.license_service import has_full_access_cached

    if not has_full_access_cached():
        window.statusBar().showMessage(tr("settings.cloud_delete_unavailable"), 5000)
        return
    if window._settings_cloud_delete_worker is not None:
        return

    dlg_1 = QMessageBox(window)
    dlg_1.setIcon(QMessageBox.Warning)
    dlg_1.setWindowTitle(tr("settings.confirm_title"))
    dlg_1.setText(tr("settings.confirm_delete_cloud_data"))
    btn_yes_1 = dlg_1.addButton(tr("btn.yes"), QMessageBox.YesRole)
    dlg_1.addButton(tr("btn.no"), QMessageBox.NoRole)
    dlg_1.setDefaultButton(btn_yes_1)
    dlg_1.exec()
    if dlg_1.clickedButton() is not btn_yes_1:
        return

    dlg_2 = QMessageBox(window)
    dlg_2.setIcon(QMessageBox.Warning)
    dlg_2.setWindowTitle(tr("settings.confirm_title"))
    dlg_2.setText(tr("settings.confirm_delete_cloud_data_second"))
    btn_yes_2 = dlg_2.addButton(tr("btn.yes"), QMessageBox.YesRole)
    dlg_2.addButton(tr("btn.no"), QMessageBox.NoRole)
    dlg_2.setDefaultButton(btn_yes_2)
    dlg_2.exec()
    if dlg_2.clickedButton() is not btn_yes_2:
        return

    from desktop_app.services.cloud_learning_service import CloudDeleteResult, delete_all_cloud_data
    from desktop_app.ui.async_worker import _TaskWorker

    window.btn_settings_delete_cloud_data.setEnabled(False)
    window.statusBar().showMessage(tr("settings.cloud_delete_in_progress"), 5000)

    worker = _TaskWorker(delete_all_cloud_data)
    window._settings_cloud_delete_worker = worker

    def _on_finished(result_obj: object) -> None:
        window._settings_cloud_delete_worker = None
        window.btn_settings_delete_cloud_data.setEnabled(True)
        if not isinstance(result_obj, CloudDeleteResult):
            msg = tr("settings.cloud_delete_failed")
            window.statusBar().showMessage(msg, 7000)
            QMessageBox.warning(window, tr("settings.confirm_title"), msg)
            return
        if result_obj.ok:
            msg = tr(
                "settings.cloud_delete_success",
                learning_runs=int(result_obj.deleted_learning_runs),
                build_events=int(result_obj.deleted_build_events),
            )
            window.statusBar().showMessage(
                msg,
                8000,
            )
            show_toast(window, msg, "success")
            return
        msg = tr("settings.cloud_delete_failed_reason", reason=str(result_obj.message or ""))
        window.statusBar().showMessage(
            msg,
            8000,
        )
        QMessageBox.warning(window, tr("settings.confirm_title"), msg)

    def _on_failed(detail: str) -> None:
        window._settings_cloud_delete_worker = None
        window.btn_settings_delete_cloud_data.setEnabled(True)
        msg = tr("settings.cloud_delete_failed")
        window.statusBar().showMessage(msg, 7000)
        QMessageBox.warning(window, tr("settings.confirm_title"), msg)

    worker.signals.finished.connect(_on_finished)
    worker.signals.failed.connect(_on_failed)
    QThreadPool.globalInstance().start(worker)


def on_settings_release_mobile_device(window) -> None:
    from desktop_app.services.license_service import has_full_access_cached

    if not has_full_access_cached():
        window.statusBar().showMessage(tr("settings.release_mobile_unavailable"), 5000)
        return
    if window._settings_release_mobile_worker is not None:
        return

    dlg_1 = QMessageBox(window)
    dlg_1.setIcon(QMessageBox.Warning)
    dlg_1.setWindowTitle(tr("settings.confirm_title"))
    dlg_1.setText(tr("settings.confirm_release_mobile_device"))
    btn_yes_1 = dlg_1.addButton(tr("btn.yes"), QMessageBox.YesRole)
    dlg_1.addButton(tr("btn.no"), QMessageBox.NoRole)
    dlg_1.setDefaultButton(btn_yes_1)
    dlg_1.exec()
    if dlg_1.clickedButton() is not btn_yes_1:
        return

    dlg_2 = QMessageBox(window)
    dlg_2.setIcon(QMessageBox.Warning)
    dlg_2.setWindowTitle(tr("settings.confirm_title"))
    dlg_2.setText(tr("settings.confirm_release_mobile_device_second"))
    btn_yes_2 = dlg_2.addButton(tr("btn.yes"), QMessageBox.YesRole)
    dlg_2.addButton(tr("btn.no"), QMessageBox.NoRole)
    dlg_2.setDefaultButton(btn_yes_2)
    dlg_2.exec()
    if dlg_2.clickedButton() is not btn_yes_2:
        return

    from desktop_app.services.license_service import release_mobile_device_binding
    from desktop_app.ui.async_worker import _TaskWorker

    window.btn_settings_release_mobile_device.setEnabled(False)
    window.statusBar().showMessage(tr("settings.release_mobile_in_progress"), 5000)

    worker = _TaskWorker(release_mobile_device_binding)
    window._settings_release_mobile_worker = worker

    def _on_finished(result_obj: object) -> None:
        window._settings_release_mobile_worker = None
        window.btn_settings_release_mobile_device.setEnabled(True)
        if not isinstance(result_obj, dict):
            msg = tr("settings.release_mobile_failed")
            window.statusBar().showMessage(msg, 7000)
            QMessageBox.warning(window, tr("settings.confirm_title"), msg)
            return
        if bool(result_obj.get("ok")):
            removed_devices = int(result_obj.get("removed_mobile_devices", 0) or 0)
            removed_acts = int(result_obj.get("removed_mobile_activations", 0) or 0)
            removed_sessions = int(result_obj.get("removed_mobile_sessions", 0) or 0)
            if removed_devices <= 0 and removed_acts <= 0 and removed_sessions <= 0:
                msg = tr("settings.release_mobile_no_device")
            else:
                msg = tr(
                    "settings.release_mobile_success",
                    devices=removed_devices,
                    activations=removed_acts,
                    sessions=removed_sessions,
                )
            window.statusBar().showMessage(msg, 8000)
            show_toast(window, msg, "success")
            return
        msg = tr("settings.release_mobile_failed_reason", reason=str(result_obj.get("message") or ""))
        window.statusBar().showMessage(msg, 8000)
        QMessageBox.warning(window, tr("settings.confirm_title"), msg)

    def _on_failed(detail: str) -> None:
        window._settings_release_mobile_worker = None
        window.btn_settings_release_mobile_device.setEnabled(True)
        msg = tr("settings.release_mobile_failed")
        window.statusBar().showMessage(msg, 7000)
        QMessageBox.warning(window, tr("settings.confirm_title"), msg)

    worker.signals.finished.connect(_on_finished)
    worker.signals.failed.connect(_on_failed)
    QThreadPool.globalInstance().start(worker)


def on_settings_reset_presets(window) -> None:
    reply = QMessageBox.question(
        window,
        tr("settings.confirm_title"),
        tr("settings.confirm_reset_presets"),
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    if reply != QMessageBox.Yes:
        return
    from desktop_app.domain.presets import BuildStore
    window.presets = BuildStore()
    window.presets.save(window.presets_path)
    window.statusBar().showMessage(tr("settings.data_cleared", name="Build Presets"), 5000)


def on_settings_clear_optimizations(window) -> None:
    reply = QMessageBox.question(
        window,
        tr("settings.confirm_title"),
        tr("settings.confirm_clear_optimizations"),
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    if reply != QMessageBox.Yes:
        return
    from desktop_app.domain.optimization_store import OptimizationStore
    window.opt_store = OptimizationStore()
    window.opt_store.save(window.opt_store_path)
    window._refresh_saved_opt_combo("siege")
    window._refresh_saved_opt_combo("wgb")
    window._refresh_saved_opt_combo("rta")
    window._refresh_saved_opt_combo("off_optimizer")
    window.statusBar().showMessage(tr("settings.data_cleared", name="Saved Optimizations"), 5000)


def on_settings_clear_teams(window) -> None:
    reply = QMessageBox.question(
        window,
        tr("settings.confirm_title"),
        tr("settings.confirm_clear_teams"),
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    if reply != QMessageBox.Yes:
        return
    from desktop_app.domain.team_store import TeamStore
    window.team_store = TeamStore()
    window.team_store.save(window.team_config_path)
    window._refresh_team_combo()
    window.statusBar().showMessage(tr("settings.data_cleared", name="Teams"), 5000)


def on_settings_check_update(window) -> None:
    from desktop_app.ui.update_flow import start_manual_update_check

    start_manual_update_check(window)


def on_settings_language_changed(window, index: int) -> None:
    import desktop_app.i18n as i18n

    code = window.choice_settings_language.currentData()
    if code and code != i18n.get_language():
        i18n.set_language(code)
        window._retranslate_ui()


def on_settings_extra_info_toggled(window, enabled: bool) -> None:
    _set_ui_show_extra_info(window, bool(enabled))
    if bool(enabled):
        window.statusBar().showMessage(tr("settings.extra_info_saved_on"), 3000)
    else:
        window.statusBar().showMessage(tr("settings.extra_info_saved_off"), 3000)


def on_settings_broken_sets_changed(window) -> None:
    excluded = window.picker_settings_broken_sets.checked
    _set_broken_slot_excluded_set_ids(window, excluded)
    names = ", ".join(SET_NAMES[sid] for sid in sorted(excluded)) or "–"
    window.statusBar().showMessage(tr("settings.broken_set_exclude_saved", sets=names), 5000)


# ================================================================
# Retranslate
# ================================================================

def retranslate_settings(window) -> None:
    import desktop_app.i18n as i18n

    for setter, key in window._settings_texts:
        setter(tr(key))
    window.picker_settings_broken_sets.retranslate()
    window.catalog_sync.refresh_text()
    refresh_settings_import_status(window)
    refresh_settings_license_status(window)
    choice = window.choice_settings_language
    _set_silently(choice, choice.setCurrentIndex, choice.findData(i18n.get_language()))
