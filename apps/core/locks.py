from __future__ import annotations

from django.db import connection


def advisory_xact_lock(key: str) -> None:
    """Chờ rồi giữ khoá theo tên tới hết transaction. Phải gọi bên trong transaction.atomic()."""
    if not connection.in_atomic_block:
        raise RuntimeError("advisory_xact_lock cần transaction.atomic()")
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [key])
