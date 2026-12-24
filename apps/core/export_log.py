from __future__ import annotations

from typing import Any

from .models import ExportLog


def log_export(user: Any, title: str, detail: str, row_count: int) -> None:
    """Gọi trước khi gửi file: mọi đường xuất Excel, PDF đều phải qua đây."""
    ExportLog.objects.create(user=user, title=title, detail=detail, row_count=row_count)
