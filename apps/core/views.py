from __future__ import annotations

import logging

from django.contrib.auth.decorators import login_not_required
from django.db import DatabaseError, connection
from django.http import HttpRequest, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from django.views.generic import TemplateView

from .scope import Scope

logger = logging.getLogger(__name__)


class HomeView(TemplateView):
    template_name = "core/home.html"
    scope = Scope.SITE  # cảnh báo sinh phiếu đếm theo Site của người xem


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
