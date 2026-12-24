"""Lệnh `run_scheduler`: vòng lặp thật trong tiến trình riêng, và các tuỳ chọn chạy một lượt."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from io import StringIO
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import CommandError, call_command
from django.db import connection
from django.utils import timezone

from apps.planning.models import SchedulerHeartbeat

from .conftest import Mill, at, make_plan, orders_of, time_rule

FAILED_RUN = "Lượt chạy của bộ định thời bị lỗi"
real_database = pytest.mark.django_db(transaction=True, serialized_rollback=True)


@contextmanager
def scheduler(folder: Path, database: str) -> Iterator[subprocess.Popen[bytes]]:
    """Chỉ rõ DB test: bộ định thời ghi phiếu thật vào DB nó nối tới."""
    with (folder / "output.log").open("wb") as output:
        process = subprocess.Popen(
            [sys.executable, "manage.py", "run_scheduler"],
            cwd=settings.BASE_DIR,
            env={**os.environ, "TMPDIR": str(folder), "APP_DB_NAME": database},
            stdout=output,
            stderr=subprocess.STDOUT,
        )
    try:
        yield process
    finally:
        process.kill()
        process.wait()


def wait_until(process: subprocess.Popen[bytes], ready: Callable[[], bool], missing: str) -> None:
    deadline = time.monotonic() + 30
    while not ready():
        assert process.poll() is None, "bộ định thời thoát sớm"
        assert time.monotonic() < deadline, missing
        time.sleep(0.1)


@real_database
def test_scheduler_writes_heartbeat_and_stops_on_sigterm(tmp_path: Path) -> None:
    started = timezone.now()
    with scheduler(tmp_path, str(connection.settings_dict["NAME"])) as process:
        wait_until(process, (tmp_path / "scheduler-heartbeat").exists, "không thấy heartbeat")
        assert SchedulerHeartbeat.objects.get().beat_at >= started
        process.send_signal(signal.SIGTERM)
        assert process.wait(timeout=10) == 0


def test_broken_run_leaves_no_heartbeat_but_loop_survives(tmp_path: Path) -> None:
    """DB hỏng: tiến trình không chết, nhưng cũng không được báo là vẫn khoẻ."""
    with scheduler(tmp_path, "khong_co_db_nay") as process:
        # Chờ đúng lượt chạy hỏng, không chờ theo giờ: máy bận thì tiến trình khởi động lâu hơn.
        log = tmp_path / "output.log"
        wait_until(process, lambda: FAILED_RUN in log.read_text("utf-8"), "không thấy lượt hỏng")
        time.sleep(1)
        assert process.poll() is None
        assert not (tmp_path / "scheduler-heartbeat").exists()
        process.send_signal(signal.SIGTERM)
        assert process.wait(timeout=10) == 0


@pytest.mark.django_db
def test_once_and_dry_run(mill: Mill) -> None:
    plan = make_plan(mill)
    time_rule(plan, at(1, 11))
    out = StringIO()
    call_command("run_scheduler", "--once", "--dry-run", stdout=out)
    assert "1 phiếu sắp sinh" in out.getvalue()
    assert "Kiểm tra tuần" in out.getvalue()
    assert orders_of(plan) == []
    assert not SchedulerHeartbeat.objects.exists()

    out = StringIO()
    call_command("run_scheduler", "--once", stdout=out)
    assert "Sinh 1 phiếu" in out.getvalue()
    assert len(orders_of(plan)) == 1
    assert SchedulerHeartbeat.objects.count() == 1
    with pytest.raises(CommandError):
        call_command("run_scheduler", "--dry-run")
