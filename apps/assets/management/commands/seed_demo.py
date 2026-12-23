from __future__ import annotations

import secrets
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import User
from apps.assets.demo import WORKSHOPS, create_assets, create_users
from apps.assets.models import Site

OWNER = "mau.he-thong"


class Command(BaseCommand):
    help = "Tạo dữ liệu mẫu: 3.600 tài sản, 3 Site, 30 người dùng. Chỉ chạy khi DEBUG bật."

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("seed_demo chỉ chạy trên máy phát triển (DEBUG=True).")
        if Site.objects.filter(name__in=WORKSHOPS).exists():
            raise CommandError("Đã có dữ liệu mẫu.")
        call_command("sync_roles", stdout=self.stdout)
        # Người tạo của dữ liệu mẫu; không có mật khẩu nên không đăng nhập được.
        owner = User(username=OWNER, is_active=False)
        owner.set_unusable_password()
        owner.save()
        password = secrets.token_urlsafe(9)
        users = list(create_users(create_assets(owner), password))
        self.stdout.write(f"Đã tạo {len(users)} người dùng, mật khẩu chung: {password}")
        self.stdout.write("Đăng nhập thử: " + ", ".join(user.username for user in users[::3]))
