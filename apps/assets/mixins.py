from __future__ import annotations

from typing import Any

from django.http import HttpRequest

from apps.core.scope import Scope


class ScopedDetailMixin:
    """Cho DetailView, UpdateView... của bảng có phạm vi Site: ngoài phạm vi thì trả 404."""

    scope = Scope.SITE
    request: HttpRequest

    def get_queryset(self) -> Any:
        return super().get_queryset().visible_to(self.request.user)  # type: ignore[misc]
