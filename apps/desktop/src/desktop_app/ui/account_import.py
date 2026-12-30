from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QObject, QThreadPool, QTimer, Slot
from PySide6.QtWidgets import QApplication, QMessageBox

from desktop_app.domain.models import AccountData
from desktop_app.domain.swex_inbox import swex_inbox_dir
from desktop_app.i18n import tr
from desktop_app.importer.sw_json_importer import load_account_from_data
from desktop_app.ui.async_worker import _TaskWorker


def _signature(stat: os.stat_result) -> str:
    return f"{stat.st_ctime_ns}:{stat.st_mtime_ns}:{stat.st_size}"


class AccountImport(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.persistence = window.account_persistence
        data_dir = self.persistence.data_dir
        self.inbox = swex_inbox_dir(data_dir) / "account.json"
        self.receipt = data_dir / "swex-inbox" / "last-imported"
        try:
            self.last_seen = self.receipt.read_text(encoding="ascii")
        except (OSError, UnicodeError):
            self.last_seen = ""
        self.worker = None
        self.pending: tuple[AccountData, str] | None = None
        self.incoming_signature: str | None = None
        self.failed_signature: str | None = None
        self.retry_after = 0.0
        self.poller = QTimer(self)
        self.poller.setInterval(3000)
        self.poller.timeout.connect(self.poll)

    def start_polling(self) -> None:
        self.poller.start()
        self.poll()

    def poll(self) -> None:
        if self.worker is not None or QApplication.activeModalWidget() is not None:
            return
        if self.pending is not None:
            self._apply_pending()
            return
        try:
            signature = _signature(self.inbox.stat())
        except OSError:
            return
        if signature != self.last_seen and (signature != self.failed_signature or monotonic() >= self.retry_after):
            self.import_file(self.inbox, signature=signature)

    def import_file(self, path: Path, *, signature: str | None = None) -> None:
        if self.worker is not None or self.pending is not None:
            return
        self.incoming_signature = signature
        source = tr("main.swex_source") if signature is not None else path.name
        self._set_controls(False)

        def read_and_save() -> tuple[AccountData, str, str | None]:
            with path.open(encoding="utf-8-sig", errors="replace") as stream:
                raw = json.load(stream)
                imported_signature = _signature(os.fstat(stream.fileno())) if signature is not None else None
            if imported_signature is not None and (
                not isinstance(raw, dict) or not isinstance(raw.get("unit_list"), list)
            ):
                raise ValueError(tr("main.swex_invalid"))
            account = load_account_from_data(raw)
            self.persistence.save(raw, source_name=source)
            if imported_signature is not None:
                try:
                    self.receipt.parent.mkdir(parents=True, exist_ok=True)
                    self.receipt.write_text(imported_signature, encoding="ascii")
                except OSError:
                    pass
            return account, source, imported_signature

        worker = _TaskWorker(read_and_save)
        self.worker = worker
        worker.signals.finished.connect(self._finished)
        worker.signals.failed.connect(self._failed)
        QThreadPool.globalInstance().start(worker)

    def clear_inbox(self) -> bool:
        try:
            self.inbox.unlink(missing_ok=True)
            return True
        except OSError:
            try:
                self.last_seen = _signature(self.inbox.stat())
                self.receipt.parent.mkdir(parents=True, exist_ok=True)
                self.receipt.write_text(self.last_seen, encoding="ascii")
            except OSError:
                pass
            return False

    def _set_controls(self, enabled: bool) -> None:
        self.window.btn_import.setEnabled(enabled)
        self.window.btn_settings_import.setEnabled(enabled)
        self.window.btn_settings_clear_snapshot.setEnabled(enabled)

    @Slot(object)
    def _finished(self, result: tuple[AccountData, str, str | None]) -> None:
        self.worker = None
        account, source, signature = result
        if signature is not None:
            self.last_seen = signature
        self.pending = account, source
        if QApplication.activeModalWidget() is None:
            self._apply_pending()
        else:
            # The poller will apply the account after the dialog closes.
            self.poller.start()

    def _apply_pending(self) -> None:
        if self.pending is None:
            return
        account, source = self.pending
        self.pending = None
        try:
            self.window._apply_saved_account(account, f"{source}\n{datetime.now():%d.%m.%Y %H:%M}")
        finally:
            self._set_controls(True)
        if self.incoming_signature is not None:
            self.window.statusBar().showMessage(tr("main.swex_imported"), 6500)

    @Slot(str)
    def _failed(self, detail: str) -> None:
        self.worker = None
        self._set_controls(True)
        if self.incoming_signature is not None:
            if self.failed_signature != self.incoming_signature:
                self.window.statusBar().showMessage(tr("main.swex_import_failed", detail=detail), 6500)
            self.failed_signature = self.incoming_signature
            self.retry_after = monotonic() + 60
        else:
            QMessageBox.critical(self.window, tr("main.import_failed"), detail)
