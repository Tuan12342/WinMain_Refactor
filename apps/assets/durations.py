from __future__ import annotations

from datetime import date


def years_months(since: date | None, today: date) -> str | None:
    """Số năm và tháng tròn đã qua, dạng `năm.tháng` với tháng hai chữ số: 5 năm 6 tháng → `5.06`.

    Chưa có ngày hoặc ngày ở tương lai thì trả None.
    """
    if since is None or since > today:
        return None
    months = (today.year - since.year) * 12 + today.month - since.month
    if today.day < since.day:
        months -= 1
    return f"{months // 12}.{months % 12:02}"
