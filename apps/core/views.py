from __future__ import annotations

import logging
from typing import Any

from django.contrib.auth.decorators import login_not_required
from django.db import DatabaseError, connection
from django.http import HttpRequest, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from django.views.generic import TemplateView

from .dashboard import ensure_defaults, tiles
from .scope import Scope

logger = logging.getLogger(__name__)


class HomeView(TemplateView):
    template_name = "core/home.html"
    scope = Scope.SITE

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        user: Any = self.request.user
        ensure_defaults(user)
        found = tiles(user)
        return super().get_context_data(
            tiles=found,
            is_editing=bool(found) and self.request.GET.get("edit") == "1",
            has_charts=any("bars" in tile for tile in found),
            **kwargs,
        )


@login_not_required
@never_cache
@require_safe
def healthz(request: HttpRequest) -> JsonResponse:
    """Chỉ nói web và DB có chạy không. Bộ định thời có healthcheck riêng."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        logger.exception("healthz: không truy vấn được DB")
        return JsonResponse({"status": "error", "database": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
