from __future__ import annotations

from django.db import connection


def next_number(key: str) -> int:
    """Cấp số tiếp theo. Dòng đếm bị khoá tới hết transaction, nên gọi sau mọi kiểm tra."""
    if not connection.in_atomic_block:
        raise RuntimeError("next_number cần transaction.atomic()")
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO core_documentcounter (key, last_value) VALUES (%s, 1) "
            "ON CONFLICT (key) DO UPDATE SET last_value = core_documentcounter.last_value + 1 "
            "RETURNING last_value",
            [key],
        )
        row = cursor.fetchone()
    return int(row[0])
