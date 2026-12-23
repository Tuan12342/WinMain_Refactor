from __future__ import annotations

from typing import Any

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.roles import FUTURE_MODELS, ROLES, role_permissions


class Command(BaseCommand):
    help = "Ghi vai trò và quyền trong roles.py vào DB. Chạy lại được; chạy sau mỗi lần migrate."

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        known = {
            f"{app}.{codename}": pk
            for pk, app, codename in Permission.objects.values_list(
                "pk", "content_type__app_label", "codename"
            )
        }
        for role in ROLES.values():
            wanted = {name for name in role_permissions(role.key) if not is_future(name)}
            if missing := sorted(wanted - known.keys()):
                raise CommandError(f"Chưa có quyền {', '.join(missing)}. Chạy migrate trước.")
            group, _ = Group.objects.get_or_create(name=role.group_name)
            group.permissions.set([known[name] for name in wanted])
        self.stdout.write(f"Đã đồng bộ {len(ROLES)} vai trò.")


def is_future(permission: str) -> bool:
    app, codename = permission.split(".")
    return f"{app}.{codename.partition('_')[2]}" in FUTURE_MODELS
