from __future__ import annotations

from typing import Any

from django.contrib.auth.backends import ModelBackend

from .roles import EXTRA_PERMISSIONS

IMPLIED = {f"accounts.{extra.codename}": extra.implies for extra in EXTRA_PERMISSIONS}


class RoleBackend(ModelBackend):
    """Quyền lẻ kéo theo quyền trên bảng: `plan_create` cho thêm, sửa, xoá kế hoạch."""

    def get_all_permissions(self, user_obj: Any, obj: Any = None) -> set[str]:
        permissions = super().get_all_permissions(user_obj, obj)
        return permissions.union(*(IMPLIED.get(name, ()) for name in permissions))
