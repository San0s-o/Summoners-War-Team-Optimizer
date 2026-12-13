import json

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMainWindow, QPushButton

from desktop_app.domain.swex_inbox import swex_inbox_dir
from desktop_app.services.account_persistence import AccountPersistence
from desktop_app.ui.account_import import AccountImport, _signature


def test_source_app_imports_standard_swex_export_with_its_own_receipt(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv("SWOT_DATA_DIR", raising=False)
    monkeypatch.delenv("SWOT_DATA_APP_NAME", raising=False)
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])

    inbox = tmp_path / "SWTO" / "swex-inbox"
    inbox.mkdir(parents=True)
    export = inbox / "account.json"
    export.write_text(json.dumps({"unit_list": [], "runes": [], "this_server_id": 6}), encoding="utf-8")
    installed_receipt = inbox / "last-imported"
    installed_receipt.write_text(_signature(export.stat()), encoding="ascii")

    window = QMainWindow()
    window.account_persistence = AccountPersistence()
    for name in ("btn_import", "btn_settings_import", "btn_settings_clear_snapshot"):
        setattr(window, name, QPushButton(window))
    imported = []
    window._apply_saved_account = lambda account, source: imported.append((account.server_id, source))
    account_import = AccountImport(window)
    assert account_import.inbox == export
    assert account_import.receipt != installed_receipt

    account_import.start_polling()
    try:
        for _ in range(100):
            if imported:
                break
            QTest.qWait(20)
        assert imported and imported[0][0] == 6
        assert window.account_persistence.snapshot_path.exists()
        assert account_import.receipt.read_text(encoding="ascii") == installed_receipt.read_text(encoding="ascii")
        account_import.poll()
        assert account_import.worker is None
        assert len(imported) == 1
    finally:
        account_import.poller.stop()
        window.close()
        app.processEvents()

    assert swex_inbox_dir(tmp_path / "SWTO") == inbox
    monkeypatch.setenv("SWOT_DATA_APP_NAME", "SWOT-dev")
    assert swex_inbox_dir(tmp_path / "SWOT-dev") == tmp_path / "SWOT-dev" / "swex-inbox"
