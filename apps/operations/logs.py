from __future__ import annotations

import logging
from contextvars import ContextVar
from typing import Any

current_request_id: ContextVar[str] = ContextVar("current_request_id", default="-")


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = current_request_id.get()
        return True


class SafeFormatter(logging.Formatter):
    """Bỏ đoạn DETAIL của PostgreSQL: nó chép nguyên dòng dữ liệu bị từ chối vào log."""

    def formatException(self, ei: Any) -> str:
        kept = []
        in_detail = False
        for line in super().formatException(ei).splitlines():
            if line.startswith("DETAIL:"):
                in_detail = True
                kept.append("DETAIL: (đã ẩn)")
            elif in_detail and line:
                # Giá trị có thể xuống dòng; ẩn tới dòng trống kết thúc thông báo lỗi.
                continue
            else:
                in_detail = False
                kept.append(line)
        return "\n".join(kept)
