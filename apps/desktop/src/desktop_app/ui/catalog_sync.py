from __future__ import annotations

from threading import Event

from PySide6.QtCore import QObject, QThreadPool, Slot
from PySide6.QtWidgets import QApplication

from desktop_app.domain.monster_catalog import refresh, refresh_icons
from desktop_app.i18n import tr
from desktop_app.ui.async_worker import _TaskWorker


class CatalogSync(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.worker = None
        self.status = "idle"
        self.pending_restart = False
        self.stop = Event()
        QApplication.instance().aboutToQuit.connect(self.stop.set)

    def start(self, *, force: bool = False) -> None:
        if self.worker is not None:
            return
        directory = self.window.monster_db.catalog_dir
        assets = self.window.assets_dir
        if directory is None:
            return

        def check() -> str:
            result = refresh(directory, force=force)
            if result in ("updated", "current"):
                try:
                    refresh_icons(directory, assets, stop=self.stop)
                except (OSError, ValueError):
                    pass
            return result

        self.status = "checking"
        self.refresh_text()
        self.window.btn_settings_check_catalog.setEnabled(False)
        worker = _TaskWorker(check)
        self.worker = worker
        worker.signals.finished.connect(self._finished)
        worker.signals.failed.connect(self._failed)
        QThreadPool.globalInstance().start(worker)

    def refresh_text(self) -> None:
        self.window.lbl_settings_catalog_status.setText(tr(f"settings.catalog_{self.status}"))

    @Slot(object)
    def _finished(self, result: str) -> None:
        self.worker = None
        self.pending_restart = self.pending_restart or result == "updated"
        self.status = "updated" if self.pending_restart else result
        self.window.btn_settings_check_catalog.setEnabled(True)
        self.refresh_text()
        if result == "updated":
            self.window.statusBar().showMessage(tr("settings.catalog_updated"), 8000)

    @Slot(str)
    def _failed(self, _detail: str) -> None:
        self.worker = None
        self.status = "updated" if self.pending_restart else "unavailable"
        self.window.btn_settings_check_catalog.setEnabled(True)
        self.refresh_text()
