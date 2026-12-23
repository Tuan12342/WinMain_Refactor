"""Khoá đăng nhập tạm theo tên đăng nhập + IP."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.locks import advisory_xact_lock

from .models import LoginAttempt


def _normalize(username: str) -> str:
    return username.strip().casefold()[:150]


class LoginLocked(Exception):
    def __init__(self, retry_after: timedelta) -> None:
        super().__init__(retry_after)
        self.retry_after = retry_after


def reserve_attempt(username: str, ip_address: str) -> LoginAttempt:
    """Ghi trước một lần thử; ném LoginLocked nếu đang bị khoá.

    Ghi trước khi kiểm mật khẩu và khoá theo từng cặp tên + IP, để nhiều yêu cầu gửi cùng lúc
    không vượt được giới hạn. Lần thử khi đang khoá không được ghi, nên không kéo dài lúc khoá.
    """
    username = _normalize(username)
    now = timezone.now()
    cutoff = now - settings.LOGIN_LOCKOUT_WINDOW
    with transaction.atomic():
        advisory_xact_lock(f"login:{ip_address}:{username}")
        latest = LoginAttempt.objects.filter(
            username=username, ip_address=ip_address, attempted_at__gt=cutoff
        ).order_by("-attempted_at")[: settings.LOGIN_LOCKOUT_MAX_FAILURES]
        times = [attempt.attempted_at for attempt in latest]
        if len(times) >= settings.LOGIN_LOCKOUT_MAX_FAILURES:
            raise LoginLocked(times[-1] - cutoff)
        attempt = LoginAttempt.objects.create(username=username, ip_address=ip_address)
    LoginAttempt.objects.filter(attempted_at__lte=cutoff).delete()
    return attempt


def clear_attempts(username: str, ip_address: str) -> None:
    LoginAttempt.objects.filter(username=_normalize(username), ip_address=ip_address).delete()
