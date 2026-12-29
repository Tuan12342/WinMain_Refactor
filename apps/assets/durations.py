from __future__ import annotations

from datetime import date


def days_since(since: date | None, today: date) -> int | None:
    """Số ngày đã qua. Chưa có ngày hoặc ngày ở tương lai thì trả None."""
    if since is None or since > today:
        return None
    return (today - since).days
