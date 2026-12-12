from __future__ import annotations

from PySide6.QtCore import QObject, QThreadPool, Slot
from PySide6.QtWidgets import QMainWindow, QPushButton

from desktop_app.i18n import tr
from desktop_app.services.update_service import UpdateCheckResult, check_latest_release
from desktop_app.ui.async_worker import _TaskWorker


class _UpdateCheck(QObject):
    def __init__(self, window: QMainWindow) -> None:
        super().__init__(window)
        self.window = window
        self.worker: _TaskWorker | None = None
        self.manual = False
        self.started = False
        self.update: UpdateCheckResult | None = None
        self.dialog = None
        self.notice: QPushButton | None = None

    def start(self, *, manual: bool = False) -> None:
        if self.started and not manual:
            return
        self.started = True
        if manual:
            self.manual = True
            self.window.btn_settings_check_update.setEnabled(False)
            self.window.statusBar().showMessage(tr("settings.update_checking"))
        if self.worker is not None:
            return

        worker = _TaskWorker(check_latest_release)
        self.worker = worker
        worker.signals.finished.connect(self._finished)
        worker.signals.failed.connect(self._failed)
        QThreadPool.globalInstance().start(worker)

    def _end_check(self) -> bool:
        self.worker = None
        was_manual = self.manual
        self.manual = False
        if was_manual:
            self.window.btn_settings_check_update.setEnabled(True)
        return was_manual

    @Slot(object)
    def _finished(self, result: object) -> None:
        if not isinstance(result, UpdateCheckResult) or not result.checked:
            self._failed(result.message if isinstance(result, UpdateCheckResult) else "")
            return

        manual = self._end_check()
        if result.update_available and result.release:
            self.update = result
            if self.notice is None:
                self.notice = QPushButton()
                self.notice.clicked.connect(self._open_update)
                self.window.statusBar().addPermanentWidget(self.notice)
            self.notice.setText(f"{tr('update.title')} · {result.latest_version}")
            self.notice.show()
            if manual:
                self.window.statusBar().clearMessage()
                self._open_update()
        else:
            self.update = None
            if self.notice is not None:
                self.notice.hide()
            if manual:
                self.window.statusBar().showMessage(
                    tr("settings.update_no_update", version=result.current_version), 5000
                )

    @Slot(str)
    def _failed(self, message: str) -> None:
        if self._end_check():
            self.window.statusBar().showMessage(message or tr("settings.update_error"), 7000)

    @Slot()
    def _open_update(self) -> None:
        if self.dialog is not None:
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        if self.update is None:
            return
        from desktop_app.ui.dialogs.update_wizard_dialog import UpdateWizardDialog

        self.dialog = UpdateWizardDialog(self.update, parent=self.window)
        self.dialog.finished.connect(self._dialog_finished)
        self.dialog.open()

    @Slot(int)
    def _dialog_finished(self, _result: int) -> None:
        if self.dialog is not None:
            self.dialog.deleteLater()
            self.dialog = None


def _update_check(window: QMainWindow) -> _UpdateCheck:
    check = getattr(window, "_app_update_check", None)
    if check is None:
        check = _UpdateCheck(window)
        window._app_update_check = check
    return check


def _start_update_check(window: QMainWindow) -> None:
    _update_check(window).start()


def start_manual_update_check(window: QMainWindow) -> None:
    _update_check(window).start(manual=True)
