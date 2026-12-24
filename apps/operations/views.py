from __future__ import annotations

import shutil
from typing import Any

from django.conf import settings
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db import connection
from django.utils import timezone
from django.views.generic import TemplateView

from apps.core.scope import Scope
from apps.planning.scheduler import silent_since

from .backups import read_backup_state

LOW_SPACE = 0.1


class SystemStatusView(PermissionRequiredMixin, TemplateView):
    # Chỉ vai trò Quản trị hệ thống có quyền này.
    permission_required = "accounts.change_user"
    scope = Scope.GLOBAL
    template_name = "operations/status.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        now = timezone.now()
        silent, last_beat = silent_since(now)
        backup = read_backup_state()
        media = shutil.disk_usage(settings.MEDIA_ROOT)
        return super().get_context_data(
            version=settings.APP_VERSION,
            scheduler_silent=silent,
            last_beat=last_beat,
            backup=backup,
            backup_stale=backup.is_stale(now),
            database_size=database_size(),
            media_free=media.free,
            media_low=media.free < media.total * LOW_SPACE,
            backup_low=backup.free < backup.total * LOW_SPACE,
            is_secure=self.request.is_secure(),
            your_ip=self.request.META["REMOTE_ADDR"],
            **kwargs,
        )


def database_size() -> int:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_database_size(current_database())")
        size: int = cursor.fetchone()[0]
    return size
