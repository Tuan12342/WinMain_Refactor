from __future__ import annotations

from math import ceil
from typing import Any

from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.forms import PasswordChangeForm as DjangoPasswordChangeForm
from django.core.exceptions import ValidationError

from apps.core.forms import StyledFormMixin

from .lockout import LoginLocked, clear_attempts, reserve_attempt


class LoginForm(StyledFormMixin, AuthenticationForm):
    error_messages = {
        "invalid_login": "Tên đăng nhập hoặc mật khẩu không đúng. Kiểm tra lại rồi thử lần nữa.",
        "inactive": "Tài khoản này đã ngưng dùng.",
        "locked": "Bạn đã nhập sai quá nhiều lần. Thử lại sau %(minutes)d phút.",
    }

    def clean(self) -> dict[str, Any]:
        username = self.cleaned_data.get("username")
        password = self.cleaned_data.get("password")
        if not username or not password or self.request is None:
            return self.cleaned_data

        ip_address = self.request.META["REMOTE_ADDR"]
        try:
            attempt = reserve_attempt(username, ip_address)
        except LoginLocked as locked:
            raise ValidationError(
                self.error_messages["locked"],
                code="locked",
                params={"minutes": ceil(locked.retry_after.total_seconds() / 60)},
            ) from locked
        try:
            cleaned_data = super().clean()
        except ValidationError:
            raise
        except Exception:
            # Máy chủ lỗi thì không tính là người dùng nhập sai.
            attempt.delete()
            raise
        clear_attempts(username, ip_address)
        return cleaned_data


class PasswordChangeForm(StyledFormMixin, DjangoPasswordChangeForm):
    def clean(self) -> dict[str, Any]:
        cleaned_data = super().clean() or self.cleaned_data
        old_password = cleaned_data.get("old_password")
        if old_password and old_password == cleaned_data.get("new_password1"):
            self.add_error("new_password1", "Mật khẩu mới phải khác mật khẩu hiện tại.")
        return cleaned_data
