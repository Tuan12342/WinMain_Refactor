"""Đọc kết quả sao lưu do container `backup` ghi (docker/backup/backup.sh)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from django.conf import settings

STALE_AFTER = timedelta(hours=26)
"""Mỗi ngày một bản; quá mốc này là đã lỡ một lần."""


@dataclass(frozen=True)
class BackupState:
    name: str = ""
    finished_at: datetime | None = None
    size: int = 0
    free: int = 0
    total: int = 0
    copy: str = "unset"
    """`ok`, `failed`, hoặc `unset` khi chưa chọn nơi thứ hai."""
    failed_at: datetime | None = None
    failed_step: str = ""

    def is_stale(self, now: datetime) -> bool:
        return self.finished_at is None or now - self.finished_at > STALE_AFTER


def read_backup_state() -> BackupState:
    folder = Path(settings.BACKUP_STATUS_DIR)
    success = _read(folder / "success.json")
    failure = _read(folder / "failure.json")
    return BackupState(
        name=success.get("name", ""),
        finished_at=_moment(success),
        size=success.get("size", 0),
        free=success.get("free", 0),
        total=success.get("total", 0),
        copy=success.get("copy", "unset"),
        failed_at=_moment(failure),
        failed_step=failure.get("step", ""),
    )


def _read(path: Path) -> dict[str, Any]:
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _moment(data: dict[str, Any]) -> datetime | None:
    return datetime.fromisoformat(data["at"]) if "at" in data else None
