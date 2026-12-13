from __future__ import annotations

import base64
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

import requests

from desktop_app.i18n import get_language, tr

APP_NAME = "SWOT"
CONFIG_FILENAME = "license_config.json"
HTTP_TIMEOUT_S = 8
RELEASE_CHECK_TIMEOUT_S = (3, 5)
MAX_DOWNLOAD_BYTES = 2 * 1024 * 1024 * 1024  # 2 GiB hard limit
ALLOWED_UPDATE_FILE_EXTS = {".exe", ".msi", ".zip"}
ALLOWED_DOWNLOAD_HOST_SUFFIXES = (
    ".github.com",
    ".githubusercontent.com",
    ".github-releases.githubusercontent.com",
    ".release-assets.githubusercontent.com",
)
SHA256_REGEX = re.compile(r"\b([a-fA-F0-9]{64})\b")


@dataclass
class ReleaseAsset:
    name: str
    download_url: str
    sha256: str | None = None


@dataclass
class ReleaseInfo:
    version: str
    tag_name: str
    name: str
    body: str
    html_url: str
    published_at: str
    asset: Optional[ReleaseAsset]
    checksum_asset: Optional[ReleaseAsset] = None


@dataclass
class DownloadResult:
    ok: bool
    message: str
    file_path: Optional[Path] = None


@dataclass
class AutoUpdateResult:
    ok: bool
    message: str
    restart_required: bool = False


@dataclass
class UpdateCheckResult:
    checked: bool
    update_available: bool
    current_version: str
    latest_version: str
    release: Optional[ReleaseInfo] = None
    message: str = ""


def _runtime_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path.cwd()


def _candidate_config_paths() -> list[Path]:
    base = _runtime_base_dir()
    candidates = [base / CONFIG_FILENAME]
    if getattr(sys, "frozen", False):
        candidates.append(base / "_internal" / CONFIG_FILENAME)
    return candidates


def _load_update_config() -> dict[str, str]:
    cfg_raw: dict[str, Any] = {}
    for cfg_path in _candidate_config_paths():
        if not cfg_path.exists():
            continue
        try:
            parsed = json_load(cfg_path)
            if isinstance(parsed, dict):
                cfg_raw = parsed
                break
        except Exception:
            continue

    app_version = (os.environ.get("SWOT_APP_VERSION") or cfg_raw.get("app_version") or "dev").strip()
    github_repo = (os.environ.get("SWOT_GITHUB_REPO") or cfg_raw.get("github_repo") or "").strip()
    asset_pattern = (os.environ.get("SWOT_UPDATE_ASSET_PATTERN") or cfg_raw.get("update_asset_pattern") or "").strip()

    return {
        "app_version": app_version,
        "github_repo": github_repo,
        "asset_pattern": asset_pattern,
    }


def json_load(path: Path) -> Any:
    import json

    return json.loads(path.read_text(encoding="utf-8"))


def _normalize_version(raw: str) -> str:
    v = (raw or "").strip()
    if v.lower().startswith("v."):
        return v[2:]
    if v.lower().startswith("v"):
        return v[1:]
    return v


def _version_tuple(raw: str) -> Optional[tuple[int, int, int, int, str]]:
    v = _normalize_version(raw)
    m = re.match(r"^(\d+)\.(\d+)(?:\.(\d+))?(?:[-+]([A-Za-z0-9._-]+))?$", v)
    if not m:
        return None
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    suffix = (m.group(4) or "").lower()
    # Stable release should sort after prerelease for same version.
    stable_rank = 1 if not suffix else 0
    return (major, minor, patch, stable_rank, suffix)


def is_newer_version(current_version: str, latest_version: str) -> bool:
    cur = _normalize_version(current_version)
    lat = _normalize_version(latest_version)
    if not lat or cur == lat:
        return False

    cur_t = _version_tuple(cur)
    lat_t = _version_tuple(lat)
    if cur_t and lat_t:
        return lat_t > cur_t
    if not cur_t and lat_t:
        return True
    if cur_t and not lat_t:
        return False
    return lat.lower() != cur.lower()


def _pick_asset(
    assets: list[dict[str, Any]], pattern: str = "", *, installed: bool = False
) -> Optional[ReleaseAsset]:
    if not assets:
        return None

    if pattern:
        try:
            rx = re.compile(pattern, re.IGNORECASE)
            for asset in assets:
                name = str(asset.get("name", ""))
                url = str(asset.get("browser_download_url", ""))
                if Path(name).suffix.lower() in ALLOWED_UPDATE_FILE_EXTS and url and rx.search(name):
                    return _package_asset(asset, name, url)
        except re.error:
            pass

    candidates: list[tuple[int, ReleaseAsset]] = []
    for asset in assets:
        name = str(asset.get("name", ""))
        url = str(asset.get("browser_download_url", ""))
        if not name or not url:
            continue

        lowered = name.lower()
        suffix = Path(lowered).suffix
        if suffix not in ALLOWED_UPDATE_FILE_EXTS:
            continue
        if installed:
            score = {".exe": 16, ".msi": 15, ".zip": 6}[suffix]
        else:
            score = {".exe": 5, ".msi": 4, ".zip": 6}[suffix]
        if "win" in lowered or "windows" in lowered:
            score += 2
        if "x64" in lowered or "amd64" in lowered:
            score += 1
        candidates.append((score, _package_asset(asset, name, url)))

    if not candidates:
        return None
    candidates.sort(key=lambda t: t[0], reverse=True)
    return candidates[0][1]


def _package_asset(asset: dict[str, Any], name: str, url: str) -> ReleaseAsset:
    digest = str(asset.get("digest") or "").lower()
    sha256 = digest.removeprefix("sha256:") if re.fullmatch(r"sha256:[0-9a-f]{64}", digest) else None
    return ReleaseAsset(name=name, download_url=url, sha256=sha256)


def _pick_checksum_asset(assets: list[dict[str, Any]], asset_name: str) -> Optional[ReleaseAsset]:
    target_name = str(asset_name or "").strip().lower()
    target_stem = Path(target_name).stem
    generic_checksum_names = {"checksums.txt", "sha256sums.txt", "sha256sum.txt"}
    for asset in assets:
        name = str(asset.get("name", "")).strip()
        url = str(asset.get("browser_download_url", "")).strip()
        if not name or not url:
            continue
        lower = name.lower()
        if "sha256" not in lower and lower not in generic_checksum_names:
            continue
        if target_stem and target_stem not in lower and lower not in generic_checksum_names:
            continue
        return ReleaseAsset(name=name, download_url=url)
    return None


def _host_is_allowed(host: str) -> bool:
    h = f".{(host or '').strip().lower().lstrip('.')}"
    return any(h.endswith(suffix) for suffix in ALLOWED_DOWNLOAD_HOST_SUFFIXES)


def _is_trusted_download_url(url: str) -> bool:
    try:
        parsed = urlparse(str(url or "").strip())
    except Exception:
        return False
    if parsed.scheme.lower() != "https":
        return False
    return _host_is_allowed(parsed.hostname or "")


def _safe_asset_filename(name: str) -> str:
    raw = Path(str(name or "")).name.strip()
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", raw).strip(" .")
    return cleaned or "update.bin"


def _extract_sha256(text: str, asset_name: str) -> Optional[str]:
    payload_name = Path(str(asset_name or "")).name
    for line in (text or "").splitlines():
        if payload_name and payload_name not in line:
            continue
        m = SHA256_REGEX.search(line)
        if m:
            return m.group(1).lower()
    fallback = SHA256_REGEX.search(text or "")
    return fallback.group(1).lower() if fallback else None


def _safe_unlink(path: Path) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


def _safe_rmtree(path: Path) -> None:
    import shutil

    try:
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)
    except OSError:
        pass


def _current_executable_path() -> Path:
    return Path(sys.executable).resolve()


def _is_frozen_runtime() -> bool:
    return bool(getattr(sys, "frozen", False))


def _extract_zip_to_staging(zip_path: Path, staging_dir: Path) -> Path:
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(staging_dir)

    top_level_dirs = [p for p in staging_dir.iterdir() if p.is_dir()]
    top_level_files = [p for p in staging_dir.iterdir() if p.is_file()]
    if len(top_level_dirs) == 1 and not top_level_files:
        return top_level_dirs[0]
    return staging_dir


def _copy_tree(src_dir: Path, dst_dir: Path) -> None:
    import shutil

    for child in src_dir.iterdir():
        target = dst_dir / child.name
        if child.is_dir():
            shutil.copytree(child, target, dirs_exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(child, target)


def _install_zip_update_via_new_exe(
    staging_dir: Path,
    payload_dir: Path,
    install_dir: Path,
    exe_path: Path,
    new_exe: Path,
) -> AutoUpdateResult:
    """Windows: launch the new EXE from staging with --apply-zip-update to self-update."""
    creationflags = (
        getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    try:
        subprocess.Popen(
            [
                str(new_exe),
                "--apply-zip-update",
                "--staging-dir", str(staging_dir),
                "--payload-dir", str(payload_dir),
                "--install-dir", str(install_dir),
                "--exe-path", str(exe_path),
                "--parent-pid", str(os.getpid()),
            ],
            creationflags=creationflags,
            close_fds=True,
        )
    except Exception as exc:
        _safe_rmtree(staging_dir)
        return AutoUpdateResult(False, tr("svc.auto_relaunch_failed", detail=str(exc)))
    return AutoUpdateResult(True, tr("svc.auto_zip_installed"), restart_required=True)


def _install_zip_update(zip_path: Path) -> AutoUpdateResult:
    if not _is_frozen_runtime():
        return AutoUpdateResult(False, tr("svc.auto_zip_only_frozen"))

    install_dir = _runtime_base_dir()
    if not install_dir.exists() or not install_dir.is_dir():
        return AutoUpdateResult(False, tr("svc.auto_install_dir_missing"))

    exe_path = _current_executable_path()
    if not exe_path.exists():
        return AutoUpdateResult(False, tr("svc.auto_exe_missing"))

    staging_dir = Path(tempfile.mkdtemp(prefix="swot-update-"))
    try:
        payload_dir = _extract_zip_to_staging(zip_path, staging_dir)
    except Exception as exc:
        _safe_rmtree(staging_dir)
        return AutoUpdateResult(False, tr("svc.auto_install_failed", detail=str(exc)))

    if sys.platform == "win32":
        new_exe = payload_dir / exe_path.name
        if not new_exe.is_file():
            _safe_rmtree(staging_dir)
            return AutoUpdateResult(False, tr("svc.auto_install_failed", detail=f"{exe_path.name} missing from ZIP"))
        return _install_zip_update_via_new_exe(staging_dir, payload_dir, install_dir, exe_path, new_exe)

    try:
        _copy_tree(payload_dir, install_dir)
    except Exception as exc:
        return AutoUpdateResult(False, tr("svc.auto_install_failed", detail=str(exc)))
    finally:
        _safe_rmtree(staging_dir)

    try:
        subprocess.Popen([str(exe_path)], close_fds=True)
    except Exception as exc:
        return AutoUpdateResult(False, tr("svc.auto_relaunch_failed", detail=str(exc)))

    return AutoUpdateResult(True, tr("svc.auto_zip_installed"), restart_required=True)


def _launch_installer(installer_path: Path) -> AutoUpdateResult:
    if not _is_frozen_runtime() or sys.platform != "win32":
        try:
            os.startfile(str(installer_path))  # type: ignore[attr-defined]
        except Exception as exc:
            return AutoUpdateResult(False, tr("svc.auto_installer_failed", detail=str(exc)))
        return AutoUpdateResult(True, tr("svc.auto_installer_started"), restart_required=False)

    exe_path = _current_executable_path()
    setup_path = str(installer_path.resolve()).replace("'", "''")
    app_path = str(exe_path).replace("'", "''")
    install_error = tr("svc.auto_install_failed", detail="").replace("'", "''")
    restart_error = tr("svc.auto_relaunch_failed", detail="").replace("'", "''")
    setup_language = "de" if get_language() == "de" else "en"
    log_path = installer_path.with_suffix(".install.log").resolve()
    log_str = str(log_path).replace("'", "''")
    script = f"""
$ErrorActionPreference = 'Stop'
$swotInstaller = '{setup_path}'
$swotExecutable = '{app_path}'
$swotLog = '{log_str}'
$swotError = '{install_error}'
try {{
    $swotParent = Get-Process -Id {os.getpid()} -ErrorAction SilentlyContinue
    if ($swotParent) {{
        Wait-Process -InputObject $swotParent -Timeout 60 -ErrorAction Stop
    }}
    $swotInstallDir = Split-Path -Parent $swotExecutable
    if ([IO.Path]::GetExtension($swotInstaller) -eq '.msi') {{
        $swotArguments = '/i "{{0}}" /passive /norestart /L*v "{{1}}"' -f $swotInstaller, $swotLog
        $swotSetup = Start-Process -FilePath 'msiexec.exe' -ArgumentList $swotArguments -Wait -PassThru -WindowStyle Normal
    }} else {{
        $swotArguments = '/SP- /SILENT /SUPPRESSMSGBOXES /NOCANCEL /CLOSEAPPLICATIONS /NORESTARTAPPLICATIONS /NORESTART /LANG={setup_language} /DIR="{{0}}" /LOG="{{1}}"' -f $swotInstallDir, $swotLog
        $swotSetup = Start-Process -FilePath $swotInstaller -ArgumentList $swotArguments -Wait -PassThru -WindowStyle Normal
    }}
    if ($swotSetup.ExitCode -ne 0) {{
        throw "Setup exit code $($swotSetup.ExitCode)."
    }}
    $swotError = '{restart_error}'
    $swotStart = New-Object System.Diagnostics.ProcessStartInfo
    $swotStart.FileName = $swotExecutable
    $swotStart.WorkingDirectory = $swotInstallDir
    $swotStart.UseShellExecute = $false
    $swotStart.EnvironmentVariables['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    $swotApp = [System.Diagnostics.Process]::Start($swotStart)
    if ($swotApp.WaitForExit(5000) -and $swotApp.ExitCode -ne 0) {{
        throw "Application exit code $($swotApp.ExitCode)."
    }}
}} catch {{
    Add-Type -AssemblyName System.Windows.Forms
    $swotMessage = $swotError + $_.Exception.Message + [Environment]::NewLine + $swotLog
    [void][System.Windows.Forms.MessageBox]::Show($swotMessage, 'SW Team Optimizer', 'OK', 'Error')
    exit 1
}}
"""
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            # Windows PowerShell can exit without running the command when detached.
            creationflags=subprocess.CREATE_NO_WINDOW,
            close_fds=True,
        )
    except Exception as exc:
        return AutoUpdateResult(False, tr("svc.auto_installer_failed", detail=str(exc)))
    return AutoUpdateResult(True, tr("svc.auto_installer_started"), restart_required=True)


def _choose_latest_release_data(releases: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for rel in releases:
        if not isinstance(rel, dict):
            continue
        if bool(rel.get("draft")):
            continue
        tag_name = str(rel.get("tag_name", "")).strip()
        if not tag_name:
            continue
        candidates.append(rel)

    if not candidates:
        return None

    def _release_sort_key(rel: dict[str, Any]) -> tuple[int, tuple[int, int, int, int, str] | tuple[str]]:
        tag_name = str(rel.get("tag_name", "")).strip()
        ver = _normalize_version(tag_name)
        ver_tuple = _version_tuple(ver)
        if ver_tuple is not None:
            return (1, ver_tuple)
        return (0, (ver.lower(),))

    candidates.sort(key=_release_sort_key, reverse=True)
    return candidates[0]


def check_latest_release() -> UpdateCheckResult:
    cfg = _load_update_config()
    current_version = cfg["app_version"]
    repo = cfg["github_repo"]

    if not repo:
        return UpdateCheckResult(
            checked=False,
            update_available=False,
            current_version=current_version,
            latest_version="",
            message=tr("svc.no_repo"),
        )

    if not current_version or current_version.lower() == "dev":
        return UpdateCheckResult(
            checked=False,
            update_available=False,
            current_version=current_version,
            latest_version="",
            message=tr("svc.no_version"),
        )

    url = f"https://api.github.com/repos/{repo}/releases/latest"
    headers = {"Accept": "application/vnd.github+json", "User-Agent": f"{APP_NAME}-updater"}

    try:
        response = requests.get(url, headers=headers, timeout=RELEASE_CHECK_TIMEOUT_S)
        data = response.json() if response.content else {}
    except requests.RequestException as exc:
        return UpdateCheckResult(
            checked=False,
            update_available=False,
            current_version=current_version,
            latest_version="",
            message=tr("svc.check_failed", detail=str(exc)),
        )
    except Exception:
        return UpdateCheckResult(
            checked=False,
            update_available=False,
            current_version=current_version,
            latest_version="",
            message=tr("svc.invalid_response"),
        )

    if response.status_code >= 400:
        msg = str(data.get("message", f"HTTP {response.status_code}")) if isinstance(data, dict) else f"HTTP {response.status_code}"
        return UpdateCheckResult(
            checked=False,
            update_available=False,
            current_version=current_version,
            latest_version="",
            message=tr("svc.check_failed", detail=msg),
        )

    if not isinstance(data, dict) or not data.get("tag_name"):
        return UpdateCheckResult(
            checked=False,
            update_available=False,
            current_version=current_version,
            latest_version="",
            message=tr("svc.unexpected_format"),
        )

    release_data = data

    tag_name = str(release_data.get("tag_name", "")).strip()
    latest_version = _normalize_version(tag_name)
    update_available = is_newer_version(current_version, latest_version)

    assets = list(release_data.get("assets") or [])
    installed = _is_frozen_runtime() and (_runtime_base_dir() / "unins000.exe").is_file()
    selected_asset = _pick_asset(assets, cfg["asset_pattern"], installed=installed)
    checksum_asset = _pick_checksum_asset(assets, selected_asset.name) if selected_asset else None

    release = ReleaseInfo(
        version=latest_version,
        tag_name=tag_name,
        name=str(release_data.get("name", "")).strip(),
        body=str(release_data.get("body", "")).strip(),
        html_url=str(release_data.get("html_url", "")).strip(),
        published_at=str(release_data.get("published_at", "")).strip(),
        asset=selected_asset,
        checksum_asset=checksum_asset,
    )

    return UpdateCheckResult(
        checked=True,
        update_available=update_available,
        current_version=current_version,
        latest_version=latest_version,
        release=release,
        message="",
    )


def download_release_asset(
    release: ReleaseInfo,
    target_dir: Path | None = None,
    progress_cb: Optional[Any] = None,
    cancel_flag: Optional[list] = None,
) -> DownloadResult:
    if not release.asset:
        return DownloadResult(False, tr("svc.no_asset"))

    if not _is_trusted_download_url(release.asset.download_url):
        return DownloadResult(False, tr("svc.download_failed", detail="Untrusted download URL."))

    safe_name = _safe_asset_filename(release.asset.name)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_UPDATE_FILE_EXTS:
        return DownloadResult(False, tr("svc.download_failed", detail=f"Unsupported asset type: {ext or 'none'}"))

    out_dir = target_dir or (Path.home() / "Downloads" / "SWOT-updates")
    out_dir.mkdir(parents=True, exist_ok=True)

    file_path = out_dir / safe_name
    temp_path = file_path.with_suffix(f"{file_path.suffix}.part")
    expected_sha256 = release.asset.sha256

    if not expected_sha256 and release.checksum_asset:
        if not _is_trusted_download_url(release.checksum_asset.download_url):
            return DownloadResult(False, tr("svc.download_failed", detail="Untrusted checksum URL."))
        try:
            checksum_response = requests.get(release.checksum_asset.download_url, timeout=HTTP_TIMEOUT_S)
            if checksum_response.status_code >= 400:
                return DownloadResult(
                    False,
                    tr("svc.download_http_fail", status=checksum_response.status_code),
                )
            expected_sha256 = _extract_sha256(checksum_response.text, safe_name)
            if not expected_sha256:
                return DownloadResult(False, tr("svc.download_failed", detail="Could not parse SHA256 checksum."))
        except requests.RequestException as exc:
            return DownloadResult(False, tr("svc.download_failed", detail=str(exc)))

    downloaded_bytes = 0
    digest = hashlib.sha256()
    try:
        with requests.get(release.asset.download_url, timeout=30, stream=True) as response:
            if response.status_code >= 400:
                return DownloadResult(False, tr("svc.download_http_fail", status=response.status_code))
            content_length = int(response.headers.get("Content-Length", 0) or 0)
            with temp_path.open("wb") as f:
                for chunk in response.iter_content(chunk_size=1024 * 128):
                    if cancel_flag and cancel_flag[0]:
                        raise ValueError("Cancelled by user.")
                    if chunk:
                        downloaded_bytes += len(chunk)
                        if downloaded_bytes > MAX_DOWNLOAD_BYTES:
                            raise ValueError("Download exceeds the maximum allowed size.")
                        digest.update(chunk)
                        f.write(chunk)
                        if progress_cb:
                            progress_cb(downloaded_bytes, content_length)
    except (ValueError, OSError) as exc:
        _safe_unlink(temp_path)
        return DownloadResult(False, tr("svc.download_failed", detail=str(exc)))
    except requests.RequestException as exc:
        _safe_unlink(temp_path)
        return DownloadResult(False, tr("svc.download_failed", detail=str(exc)))

    actual_sha256 = digest.hexdigest().lower()
    if downloaded_bytes == 0:
        _safe_unlink(temp_path)
        return DownloadResult(False, tr("svc.download_failed", detail="Empty download."))
    if expected_sha256 and actual_sha256 != expected_sha256:
        _safe_unlink(temp_path)
        return DownloadResult(False, tr("svc.download_failed", detail="Checksum mismatch."))

    try:
        temp_path.replace(file_path)
    except OSError as exc:
        _safe_unlink(temp_path)
        return DownloadResult(False, tr("svc.download_failed", detail=str(exc)))
    return DownloadResult(True, tr("svc.download_ok"), file_path=file_path)


def apply_update(downloaded_path: Path) -> AutoUpdateResult:
    ext = downloaded_path.suffix.lower()
    if ext == ".zip":
        return _install_zip_update(downloaded_path)
    if ext in {".exe", ".msi"}:
        return _launch_installer(downloaded_path)
    return AutoUpdateResult(False, tr("svc.download_failed", detail=f"Unsupported asset type: {ext or 'none'}"))


def auto_update_from_release(release: ReleaseInfo, target_dir: Path | None = None) -> AutoUpdateResult:
    downloaded = download_release_asset(release, target_dir=target_dir)
    if not downloaded.ok or not downloaded.file_path:
        return AutoUpdateResult(False, downloaded.message)
    return apply_update(downloaded.file_path)
