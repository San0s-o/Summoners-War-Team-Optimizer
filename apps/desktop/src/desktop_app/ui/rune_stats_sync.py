from __future__ import annotations

from time import monotonic

from PySide6.QtCore import QObject, QThreadPool, QTimer, Slot

from desktop_app.services.rune_stats_sync import sync_rune_stats
from desktop_app.ui.async_worker import _TaskWorker


class RuneStatsSync(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.worker = None
        self.last_request = None
        self.next_download = 0.0
        self.poller = QTimer(self)
        self.poller.setInterval(15000)
        self.poller.timeout.connect(self.poll)

    def start(self) -> None:
        self.poller.start()
        self.poll()

    def poll(self) -> None:
        if self.worker is not None:
            return
        account = self.window.account
        server_id = account.server_id if account else 0
        monster_ids = tuple(sorted({u.unit_master_id for u in account.units_by_id.values() if u.unit_master_id > 0})) if account else ()
        share = self.window.chk_settings_share_rune_stats.isChecked()
        share_artifacts = self.window.chk_settings_share_artifact_stats.isChecked()
        request = server_id, monster_ids
        download = bool(monster_ids) and (request != self.last_request or monotonic() >= self.next_download)
        if not download and not share and not share_artifacts:
            return
        if download:
            self.last_request = request
            self.next_download = monotonic() + 60
        data_dir = self.window.account_persistence.data_dir
        worker = _TaskWorker(lambda: sync_rune_stats(
            data_dir, monster_ids, server_id, share=share, download=download, share_artifacts=share_artifacts,
        ))
        self.worker = worker
        worker.signals.finished.connect(self.finished)
        worker.signals.failed.connect(self.failed)
        QThreadPool.globalInstance().start(worker)

    @Slot(object)
    def finished(self, downloaded: bool) -> None:
        if downloaded:
            self.next_download = monotonic() + 300
        self.worker = None

    @Slot(str)
    def failed(self, _detail: str) -> None:
        self.worker = None
