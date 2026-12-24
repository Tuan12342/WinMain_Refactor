"""Ghi `GenerationLog`: mỗi cặp (luật, nguồn) một dòng, thử lại thì cập nhật dòng đó."""

from __future__ import annotations

import logging
from typing import Any

from django.core.exceptions import ValidationError
from django.db.models import F, Value
from django.db.models.functions import Least
from django.utils import timezone

from .models import GenerationLog
from .rule_models import Rule

logger = logging.getLogger(__name__)
Result = GenerationLog.Result
ATTEMPT_CAP = 999
"""Đủ để biết là hỏng lâu rồi; không để số đếm vượt cột."""


def write(
    rule: Rule, source: Any, result: str, reason: str = "", order: Any = None, **extra: Any
) -> None:
    """`source`: kỳ, lần đọc hoặc sự kiện, tuỳ loại luật."""
    key = {
        "kind": rule.kind,
        "rule_id": rule.pk,
        GenerationLog.SOURCES[rule.kind]: source,
    }
    values = {
        "result": result,
        "reason": reason,
        "work_order": order,
        "rule_name": rule.name,
        **extra,
    }
    row, created = GenerationLog.objects.get_or_create(
        **key, defaults={**values, "plan_id": rule.plan_id}
    )
    if created:
        return
    GenerationLog.objects.filter(pk=row.pk).update(
        **values,
        attempts=Least(F("attempts") + 1, Value(ATTEMPT_CAP)),
        updated_at=timezone.now(),
    )


def write_failure(rule: Rule, source: Any, error: Exception) -> str:
    """Gọi trong khối `except`, sau khi savepoint đã huỷ. Trả lý do để hiện cho người dùng."""
    logger.exception("Luật %s %s không sinh được phiếu", rule.kind, rule.pk)
    if isinstance(error, ValidationError):
        reason = " ".join(error.messages)
    else:
        # Nội dung lỗi DB có thể chứa dữ liệu; chi tiết nằm trong log máy chủ.
        reason = f"Lỗi hệ thống ({type(error).__name__}), xem log máy chủ."
    write(rule, source, Result.FAILED, reason)
    return reason


def settle(rows: Any, reason: str) -> None:
    """Các dòng lỗi không còn gì để thử lại."""
    rows.filter(result=Result.FAILED).update(
        result=Result.SKIPPED, reason=reason, updated_at=timezone.now()
    )
