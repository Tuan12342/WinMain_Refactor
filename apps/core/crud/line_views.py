"""Dòng con của một mục danh mục, ví dụ vật tư của BOM."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpRequest, HttpResponseBase
from django.shortcuts import get_object_or_404
from django.urls import reverse

from apps.core.lines.section import LinePanel, LineSection
from apps.core.lines.views import LineActions, LineListActions, LineOwnerView
from apps.core.scope import Scope

from .definition import CatalogDefinition, find


def catalog_panel(
    definition: CatalogDefinition, item: Any, section: LineSection, user: Any, **options: Any
) -> LinePanel:
    can_edit = definition.allows(user, "change")
    url = reverse("core:catalog_lines", args=[definition.slug, item.pk, section.key])
    return LinePanel(section, item, url, can_edit, can_edit, **options)


class CatalogLineOwnerView(LineOwnerView):
    # Danh mục dùng chung cho cả nhà máy, không gắn tài sản.
    scope = Scope.GLOBAL
    definition: CatalogDefinition

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        definition = find(kwargs.pop("slug"))
        if definition is None:
            raise Http404
        # Trang có các dòng này là trang sửa, nên xem cũng cần quyền sửa.
        if not definition.allows(request.user, "change"):
            raise PermissionDenied
        self.definition = definition
        self.user = request.user
        self.owner = get_object_or_404(definition.queryset(), pk=kwargs.pop("pk"))
        self.sections = {section.key: section for section in definition.sections}
        return super().dispatch(request, *args, **kwargs)

    def make_panel(self, key: str, **options: Any) -> LinePanel:
        return catalog_panel(self.definition, self.owner, self.sections[key], self.user, **options)

    def lock(self, key: str) -> None:
        locked = self.definition.model._default_manager.select_for_update()
        self.owner = get_object_or_404(locked, pk=self.owner.pk)

    def log(self, section: LineSection, old: str, new: str) -> None:
        """Danh mục không có nhật ký thay đổi."""


class CatalogLineListView(LineListActions, CatalogLineOwnerView):
    pass


class CatalogLineView(LineActions, CatalogLineOwnerView):
    pass
