"""Ô chọn tìm trên máy chủ, cho bảng có quá nhiều dòng để liệt kê hết."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django import forms
from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet
from django.http import Http404, HttpRequest, JsonResponse
from django.urls import reverse
from django.views import View

from apps.core.crud.listing import query_text, search
from apps.core.scope import Scope

MAX_RESULTS = 30


@dataclass(frozen=True)
class Lookup:
    key: str
    permission: str
    queryset: Callable[[Any], QuerySet[Any]]
    """Nhận người đang tìm, trả các dòng người đó được thấy."""
    search: tuple[str, ...]


_registry: dict[str, Lookup] = {}


def register_lookup(*lookups: Lookup) -> None:
    for lookup in lookups:
        if lookup.key in _registry:
            raise ValueError(f"Ô tìm {lookup.key} khai báo hai lần")
        _registry[lookup.key] = lookup


class LookupView(View):
    scope = Scope.SITE

    def get(self, request: HttpRequest, lookup: str) -> JsonResponse:
        found = _registry.get(lookup)
        if found is None:
            raise Http404
        if not request.user.has_perm(found.permission):
            raise PermissionDenied
        items = search(found.queryset(request.user), found.search, query_text(request))
        return JsonResponse(
            {"items": [{"value": str(i.pk), "text": str(i)} for i in items[:MAX_RESULTS]]}
        )


class _LookupWidget:
    """Chỉ in ra các mục đang chọn; mục khác do trình duyệt hỏi `LookupView`."""

    choices: Any
    attrs: dict[str, Any]

    def __init__(self, lookup: str, **kwargs: Any) -> None:
        self.lookup = lookup
        super().__init__(**kwargs)

    def get_context(self, name: str, value: Any, attrs: Any) -> dict[str, Any]:
        context: dict[str, Any] = super().get_context(name, value, attrs)  # type: ignore[misc]
        context["widget"]["attrs"]["data-lookup"] = reverse("core:lookup", args=[self.lookup])
        return context

    def optgroups(self, name: str, value: list[str], attrs: Any = None) -> Any:
        every = self.choices
        chosen = [int(pk) for pk in value if str(pk).isascii() and str(pk).isdigit()]
        self.choices = [
            (item.pk, every.field.label_from_instance(item))
            for item in every.queryset.filter(pk__in=chosen)
        ]
        if not getattr(self, "allow_multiple_selected", False):
            self.choices = [("", every.field.empty_label or ""), *self.choices]
        try:
            return super().optgroups(name, value, attrs)  # type: ignore[misc]
        finally:
            self.choices = every


class LookupSelect(_LookupWidget, forms.Select):
    pass


class LookupSelectMultiple(_LookupWidget, forms.SelectMultiple):
    pass
