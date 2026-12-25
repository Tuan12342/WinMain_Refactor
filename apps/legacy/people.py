"""Người dùng, vai trò, quyền lẻ. Không có mật khẩu cũ: quản trị cấp mật khẩu tạm từng người."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.models import Group, Permission

from apps.accounts.models import User
from apps.accounts.roles import (
    ADMIN_ROLE,
    ASSET_ROLES,
    EXTRA_PERMISSIONS,
    GROUP_NAMES,
    MAINTENANCE_ROLES,
)

from .context import Context
from .source import Row

STAND_IN = "site-cu"
"""Tài khoản tắt sẵn, đứng tên tin nhắn và file mà site cũ không cho biết của ai."""


def load_users(context: Context) -> None:
    groups = dict(Group.objects.filter(name__in=GROUP_NAMES).values_list("name", "pk"))
    extras = dict(
        Permission.objects.filter(content_type__app_label="accounts").values_list("codename", "pk")
    )
    for pk, row in context.source.rows("res.users").items():
        user = save_user(context, pk, row)
        others = user.groups.exclude(name__in=GROUP_NAMES)
        user.groups.set([*others, *(groups[name] for name in role_names(row))])
        managed = [extras[extra.codename] for extra in EXTRA_PERMISSIONS]
        kept = user.user_permissions.exclude(pk__in=managed)
        user.user_permissions.set([*kept, *(extras[name] for name in extra_names(row))])
    context.forget("res.users")


def save_user(context: Context, pk: int, row: Row) -> User:
    values = user_values(row)
    username, limit = values["username"], User._meta.get_field("username").max_length or 0
    if len(username) > limit:
        raise ValueError(f"Tên đăng nhập của người dùng {pk} dài quá {limit} ký tự.")
    user = User.objects.filter(legacy_id=pk).first()
    if user is None:
        user = User.objects.filter(username=username, legacy_id=None).first()
        if user is not None and user.is_superuser:
            raise ValueError(
                f"Tài khoản quản trị {username} trùng tên với người dùng {pk} của site cũ. "
                "Đổi tên tài khoản quản trị rồi chạy lại."
            )
        if user is not None:
            context.issue("Trùng tên đăng nhập", "res.users", row, "login", "Dùng tài khoản có sẵn")
    if user is None:
        user = User(must_change_password=True)
        user.set_unusable_password()
    user.legacy_id = pk
    for name, value in values.items():
        setattr(user, name, value)
    user.save()
    return user


def user_values(row: Row) -> dict[str, Any]:
    last, _, first = str(row["name"] or "").strip().rpartition(" ")
    return {
        "username": str(row["login"]).strip(),
        "last_name": last[:150],
        "first_name": first[:150],
        "email": str(row["email"] or "").strip()[:254],
        "is_active": bool(row["active"]),
    }


def role_names(row: Row) -> set[str]:
    """Vai trò cao nhất ở mỗi thang; vai trò trên đã gồm vai trò dưới."""
    held = set(row["groups_id"])
    ladders = (MAINTENANCE_ROLES, ASSET_ROLES, (ADMIN_ROLE,))
    found = (next((r for r in ladder if r.legacy_group_id in held), None) for ladder in ladders)
    return {role.group_name for role in found if role}


def extra_names(row: Row) -> set[str]:
    held = set(row["groups_id"])
    return {extra.codename for extra in EXTRA_PERMISSIONS if extra.legacy_group_id in held}


def stand_in() -> User:
    user = User.objects.filter(username=STAND_IN).first()
    if user is None:
        user = User(username=STAND_IN, last_name="Dữ liệu", first_name="site cũ", is_active=False)
        user.set_unusable_password()
        user.save()
    return user


def users_without_password() -> int:
    """Người đang dùng nhưng chưa được cấp mật khẩu tạm."""
    found = User.objects.filter(legacy_id__isnull=False, is_active=True)
    return sum(not user.has_usable_password() for user in found)
