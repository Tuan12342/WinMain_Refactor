from __future__ import annotations

import signal
import tempfile
from pathlib import Path
from threading import Event
from types import FrameType
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand

# compose.yaml đọc tuổi của file này để biết tiến trình còn sống.
HEARTBEAT_FILE = Path(tempfile.gettempdir()) / "scheduler-heartbeat"


class Command(BaseCommand):
    help = "Chạy tác vụ nền theo chu kỳ. Phase 8 thêm việc sinh phiếu vào run_jobs()."

    def handle(self, *args: Any, **options: Any) -> None:
        stop = Event()

        def request_stop(signum: int, frame: FrameType | None) -> None:
            stop.set()

        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)

        self.stdout.write("Bộ định thời đã chạy.")
        while not stop.is_set():
            self.run_jobs()
            HEARTBEAT_FILE.touch()
            stop.wait(settings.SCHEDULER_INTERVAL.total_seconds())
        self.stdout.write("Bộ định thời đã dừng.")

    def run_jobs(self) -> None:
        """Chưa có tác vụ nào."""
