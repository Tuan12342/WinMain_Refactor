from __future__ import annotations

import logging
import signal
import tempfile
from pathlib import Path
from threading import Event
from types import FrameType
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import close_old_connections
from django.utils import timezone

from apps.planning.generation import generation_enabled, shown
from apps.planning.models import MeterRule
from apps.planning.scheduler import pending, run_all

logger = logging.getLogger(__name__)
# compose.yaml đọc tuổi của file này để biết tiến trình còn sống.
HEARTBEAT_FILE = Path(tempfile.gettempdir()) / "scheduler-heartbeat"


class Command(BaseCommand):
    help = "Sinh phiếu theo kế hoạch bảo trì, lặp theo chu kỳ cho tới khi nhận SIGTERM."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--once", action="store_true", help="Chạy một lượt rồi thoát.")
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Cùng với --once: chỉ liệt kê phiếu sắp sinh, không ghi gì.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if options["dry_run"]:
            if not options["once"]:
                raise CommandError("--dry-run phải đi cùng --once.")
            self.list_pending()
            return
        if options["once"]:
            self.run_jobs(Event())
            return
        self.loop()

    def loop(self) -> None:
        stop = Event()

        def request_stop(signum: int, frame: FrameType | None) -> None:
            stop.set()

        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)

        self.stdout.write("Bộ định thời đã chạy.")
        while not stop.is_set():
            # DB khởi động lại giữa chừng thì lượt sau dùng kết nối mới.
            close_old_connections()
            try:
                self.run_jobs(stop)
            except Exception:
                # Không ghi heartbeat: hỏng liên tục thì healthcheck và cảnh báo trên web sẽ báo.
                logger.exception("Lượt chạy của bộ định thời bị lỗi")
            else:
                HEARTBEAT_FILE.touch()
            stop.wait(settings.SCHEDULER_INTERVAL.total_seconds())
        self.stdout.write("Bộ định thời đã dừng.")

    def run_jobs(self, stop: Event) -> None:
        result, retried = run_all(timezone.now(), stop.is_set)
        if result.created or result.failures or retried:
            self.stdout.write(
                f"Sinh {len(result.created)} phiếu, thử lại được {retried}, "
                f"lỗi {len(result.failures)}."
            )

    def list_pending(self) -> None:
        found = pending(timezone.now())
        for item in found:
            assert item.due is not None  # noqa: S101 (`pending` đã lọc)
            self.stdout.write(f"{shown(item.due)}  {item.rule.plan} / {item.rule.name}")
        meter_rules = MeterRule.objects.generating().select_related("plan", "meter").order_by("pk")
        for rule in meter_rules:
            self.stdout.write(f"Luật thông số đang bật: {rule.plan} / {rule.name} ({rule.meter})")
        self.stdout.write(
            f"{len(found)} phiếu sắp sinh, {len(meter_rules)} luật thông số đang bật. Chưa ghi gì."
        )
        if not generation_enabled():
            self.stdout.write("Tự sinh phiếu đang TẮT: bật lên thì các phiếu trên mới được sinh.")
