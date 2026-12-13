from __future__ import annotations

import os
from pathlib import Path


def swex_inbox_dir(data_dir: Path) -> Path:
    # SWEX launches independently of SWTO and defaults to the installed app name.
    # Source runs keep their own snapshots and receipts but use the same incoming files.
    if data_dir.name == "SWOT-dev" and not any(
        os.environ.get(key, "").strip() for key in ("SWOT_DATA_DIR", "SWOT_DATA_APP_NAME")
    ):
        data_dir = data_dir.with_name("SWTO")
    return data_dir / "swex-inbox"
