"""Dựng hai phiên DB thật chạy chồng lên nhau, có điểm hẹn để kết quả không tuỳ may rủi."""

from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from django.db import connection, transaction


def someone_is_blocked() -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_stat_clear_snapshot()")
        cursor.execute(
            "SELECT count(*) FROM pg_stat_activity "
            "WHERE datname = current_database() AND wait_event_type = 'Lock'"
        )
        return bool(cursor.fetchone()[0])


def wait_until_blocked(seconds: float = 10) -> None:
    deadline = time.monotonic() + seconds
    while not someone_is_blocked() and time.monotonic() < deadline:
        time.sleep(0.05)


def overlap(
    first: Callable[[], object], second: Callable[[], object]
) -> list[BaseException | None]:
    """Chạy `first` trong transaction còn mở, rồi chạy `second` ở kết nối khác.

    `first` chỉ ghi xong khi `second` đã xong hoặc đang chờ khoá. Trả lỗi của từng bên.
    """
    written, finished = Event(), Event()

    def run_first() -> BaseException | None:
        try:
            with transaction.atomic():
                first()
                written.set()
                deadline = time.monotonic() + 10
                while not finished.is_set() and time.monotonic() < deadline:
                    if someone_is_blocked():
                        break
                    time.sleep(0.05)
        except Exception as error:
            return error
        finally:
            written.set()
            connection.close()
        return None

    def run_second() -> BaseException | None:
        try:
            assert written.wait(timeout=10)
            second()
        except Exception as error:
            return error
        finally:
            finished.set()
            connection.close()
        return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run_first), pool.submit(run_second)]
        return [future.result(timeout=30) for future in futures]
