from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
import time
import zlib
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Event

import requests


CATALOG_FILENAME = "monster-catalog.json.gz"
CHECKSUM_FILENAME = "monster-catalog.sha256"
_RELEASE_URL = (
    "https://github.com/San0s-o/Summoners-War-Team-Optimizer"
    "/releases/download/monster-data-v1"
)
_ICON_URL = "https://swarfarm.com/static/herders/images"
_CHECK_INTERVAL = 24 * 60 * 60
_MAX_CATALOG_SIZE = 24 * 1024 * 1024
_MAX_ICONS_PER_CHECK = 32


def decode_catalog(data: bytes) -> dict:
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as archive:
            payload = archive.read(_MAX_CATALOG_SIZE + 1)
    except (OSError, EOFError, zlib.error) as error:
        raise ValueError("Invalid compressed monster catalog.") from error
    if len(payload) > _MAX_CATALOG_SIZE:
        raise ValueError("Monster catalog is too large.")
    catalog = json.loads(payload)
    if not isinstance(catalog, dict) or catalog.get("schema") != 1:
        raise ValueError("Unsupported monster catalog schema.")
    monsters = catalog.get("monsters")
    skills = catalog.get("skills")
    if (
        not isinstance(monsters, list)
        or not monsters
        or not all(isinstance(row, dict) and isinstance(row.get("com2us_id"), int)
                   and row["com2us_id"] > 0 and row.get("name") for row in monsters)
        or not isinstance(skills, dict)
        or not skills
        or not all(key.isdecimal() and isinstance(row, dict) for key, row in skills.items())
    ):
        raise ValueError("Invalid monster or skill records.")
    return catalog


def _download(url: str, limit: int) -> bytes:
    with requests.get(url, timeout=(4, 8), stream=True) as response:
        response.raise_for_status()
        data = bytearray()
        for chunk in response.iter_content(chunk_size=65536):
            data.extend(chunk)
            if len(data) > limit:
                raise ValueError("Download is too large.")
    return bytes(data)


def _replace_file(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as pending:
        tmp = Path(pending.name)
    try:
        tmp.write_bytes(data)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def refresh(cache_dir: Path, *, force: bool = False) -> str:
    checked = cache_dir / "last-checked"
    if not force and checked.exists() and time.time() - checked.stat().st_mtime < _CHECK_INTERVAL:
        return "skipped"
    cache_dir.mkdir(parents=True, exist_ok=True)
    checked.touch()
    checksum = _download(f"{_RELEASE_URL}/{CHECKSUM_FILENAME}", 128).decode("ascii").strip()
    if not re.fullmatch(r"[0-9a-f]{64}", checksum):
        raise ValueError("Invalid monster catalog checksum.")

    path = cache_dir / CATALOG_FILENAME
    old_data = path.read_bytes() if path.is_file() else b""
    if hashlib.sha256(old_data).hexdigest() == checksum:
        decode_catalog(old_data)
        return "current"

    data = _download(f"{_RELEASE_URL}/{CATALOG_FILENAME}", _MAX_CATALOG_SIZE)
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError("Monster catalog checksum does not match the download.")
    decode_catalog(data)
    _replace_file(path, data)
    return "updated"


def refresh_icons(cache_dir: Path, bundled_assets: Path, *, stop: Event) -> None:
    catalog = decode_catalog((cache_dir / CATALOG_FILENAME).read_bytes())
    portraits = (
        (f"icons/{row['com2us_id']}.png", "monsters", row.get("image_filename"))
        for row in catalog["monsters"]
    )
    skills = (
        (f"skills/{name}", "skills", name)
        for name in {row.get("icon_filename") for row in catalog["skills"].values()
                     if isinstance(row.get("icon_filename"), str)}
    )
    attempted = 0
    deadline = time.monotonic() + 6
    for entries in (portraits, skills):
        for relative, kind, filename in entries:
            if stop.is_set() or time.monotonic() >= deadline or attempted >= _MAX_ICONS_PER_CHECK:
                return
            if not isinstance(filename, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+\.png", filename):
                continue
            path = cache_dir / relative
            missing = path.with_suffix(".missing")
            if path.exists() or (bundled_assets / relative).exists() or missing.exists():
                continue
            attempted += 1
            try:
                image = _download(f"{_ICON_URL}/{kind}/{filename}", 1024 * 1024)
                if image.startswith(b"\x89PNG\r\n\x1a\n"):
                    _replace_file(path, image)
            except requests.HTTPError as error:
                if error.response is None or error.response.status_code != 404:
                    return
                _replace_file(missing, b"")
            except (requests.RequestException, ValueError):
                return
