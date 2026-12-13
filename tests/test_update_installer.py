from __future__ import annotations

import base64

from desktop_app.services import update_service


def test_windows_setup_shows_progress_and_handles_its_own_restart(monkeypatch, tmp_path):
    commands = []
    installer = tmp_path / "SWTO Update.exe"

    monkeypatch.setattr(update_service, "_is_frozen_runtime", lambda: True)
    monkeypatch.setattr(update_service.sys, "platform", "win32")
    monkeypatch.setattr(update_service, "_current_executable_path", lambda: tmp_path / "SWTO.exe")
    monkeypatch.setattr(update_service, "get_language", lambda: "de")
    monkeypatch.setattr(update_service.subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)

    def record_process(command, *, creationflags, close_fds):
        commands.append(command)
        assert creationflags == 0x08000000
        assert close_fds

    monkeypatch.setattr(update_service.subprocess, "Popen", record_process)

    result = update_service.apply_update(installer)

    assert result.ok and result.restart_required
    script = base64.b64decode(commands[0][-1]).decode("utf-16-le")
    assert " /SILENT " in script
    assert "/VERYSILENT" not in script
    assert "-WindowStyle Hidden" not in script
    assert "/LANG=de" in script
    assert "/SWTOAUTOSTART=1" in script
    launch = "Start-Process -FilePath $swotInstaller -ArgumentList $swotArguments -WindowStyle Normal"
    assert f"{launch}\n        exit 0" in script
