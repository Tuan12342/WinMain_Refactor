from __future__ import annotations

from typing import Any

from django import template
from django.urls import reverse
from django.utils import timezone

from apps.planning.models import GenerationLog
from apps.planning.scheduler import silent_since

register = template.Library()


@register.inclusion_tag("planning/alerts.html")
def planning_alerts(user: Any) -> dict[str, Any]:
    """Cảnh báo cho người theo dõi việc sinh phiếu: Quản trị và Quản lý bảo trì."""
    if not user.has_perm("planning.view_generationlog"):
        return {}
    silent, last_beat = silent_since(timezone.now())
    return {
        "silent": silent,
        "last_beat": last_beat,
        "exhausted": GenerationLog.objects.exhausted().visible_to(user).count(),
        "exhausted_url": f"{reverse('core:list', args=['generation-logs'])}?preset=exhausted",
    }
