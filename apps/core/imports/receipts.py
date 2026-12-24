"""Mỗi lần xem trước chỉ được ghi một lần, dù người dùng bấm nút hai lần hay gửi lại trang.

Mã đã dùng nằm ở bảng riêng, không nằm trong phiên: phiên bị ghi đè cả cụm nên hai tab mở cùng
lúc có thể làm mã đã dùng sống lại.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from uuid import uuid4

from django.core import signing
from django.utils import timezone

from apps.core.models import UsedImport

SALT = "core.import"
MAX_AGE = timedelta(days=1)


def issue(user: Any) -> str:
    return signing.dumps({"id": uuid4().hex, "user": user.pk}, salt=SALT)


def claim(user: Any, token: str) -> bool:
    """Dùng mã. Phải gọi trong transaction: yêu cầu thứ hai chờ tới khi yêu cầu đầu ghi xong."""
    try:
        data = signing.loads(token, salt=SALT, max_age=MAX_AGE)
    except signing.BadSignature:
        return False
    if data["user"] != user.pk:
        return False
    # Mã quá hạn đã bị chữ ký chặn nên không cần nhớ nữa.
    UsedImport.objects.filter(used_at__lt=timezone.now() - 2 * MAX_AGE).delete()
    return UsedImport.objects.get_or_create(pk=data["id"])[1]
