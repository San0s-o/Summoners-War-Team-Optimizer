from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def _copy_tree(src_dir: Path, dst_dir: Path) -> None:
    for child in src_dir.iterdir():
        target = dst_dir / child.name
        if child.is_dir():
            shutil.copytree(child, target, dirs_exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(child, target)


def _safe_rmtree(path: Path) -> None:
    try:
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
    except OSError:
        pass


def _copy_with_retries(src_dir: Path, dst_dir: Path, retries: int = 80, delay_s: float = 0.25) -> bool:
    for _ in range(retries):
        try:
            _copy_tree(src_dir, dst_dir)
            return True
        except Exception:
            time.sleep(delay_s)
    return False


def _relaunch_app(exe_path: Path) -> bool:
    creationflags = 0
    if sys.platform == "win32":
        creationflags = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
    try:
        subprocess.Popen(
            [str(exe_path)],
            cwd=str(exe_path.parent),
            creationflags=creationflags,
            close_fds=True,
        )
        return True
    except Exception:
        return False


def _wait_for_parent_exit(parent_pid: int) -> bool:
    if sys.platform != "win32" or parent_pid <= 0:
        # Older packaged applications invoke this helper without the parent PID.
        time.sleep(0.8)
        return True

    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    parent = kernel.OpenProcess(0x00100000, False, parent_pid)  # SYNCHRONIZE
    if not parent:
        return ctypes.get_last_error() == 87  # Process already exited.
    try:
        return kernel.WaitForSingleObject(parent, 60_000) == 0  # WAIT_OBJECT_0
    finally:
        kernel.CloseHandle(parent)


def _report_error(message: str) -> None:
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, "SW Team Optimizer", 0x10)
    else:
        print(message, file=sys.stderr)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--apply-zip-update", action="store_true")
    parser.add_argument("--staging-dir", required=True)
    parser.add_argument("--payload-dir", required=True)
    parser.add_argument("--install-dir", required=True)
    parser.add_argument("--exe-path", required=True)
    parser.add_argument("--parent-pid", type=int, default=0)
    return parser


def run_apply_zip_update(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if not args.apply_zip_update:
        return 2

    staging_dir = Path(args.staging_dir).resolve()
    payload_dir = Path(args.payload_dir).resolve()
    install_dir = Path(args.install_dir).resolve()
    exe_path = Path(args.exe_path).resolve()
    if (
        staging_dir.parent != Path(tempfile.gettempdir()).resolve()
        or not staging_dir.name.startswith("swot-update-")
        or not payload_dir.is_relative_to(staging_dir)
        or staging_dir.is_relative_to(install_dir)
        or install_dir.is_relative_to(staging_dir)
        or exe_path.parent != install_dir
        or not (payload_dir / exe_path.name).is_file()
    ):
        return 2
    if not _wait_for_parent_exit(args.parent_pid):
        _report_error("The application did not close in time. Restart SW Team Optimizer and try the update again.")
        return 5

    copy_ok = _copy_with_retries(payload_dir, install_dir)
    _safe_rmtree(staging_dir)
    if not copy_ok:
        _report_error(f"The update could not be copied to {install_dir}.")
        return 3
    if not _relaunch_app(exe_path):
        _report_error(f"The update was copied. Start the application from {exe_path}.")
        return 4
    return 0
