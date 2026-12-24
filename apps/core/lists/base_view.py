"""Phần chung của các view danh sách: kiểm quyền, đọc trạng thái, dựng nhóm và trang."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

from django.core.exceptions import PermissionDenied
from django.core.paginator import Page, Paginator
from django.db.models import QuerySet
from django.http import Http404, HttpRequest, HttpResponseBase
from django.urls import reverse
from django.views import View

from apps.core.crud.listing import PAGE_SIZE
from apps.core.scope import Scope

from .definition import ListDefinition, find_list
from .grouping import Group, groups_of
from .state import ListState

CARDS_PER_PAGE = 20
GROUPS_PER_PAGE = 100


@dataclass(frozen=True)
class Header:
    label: str
    kind: str
    sort_url: str = ""
    direction: str = ""
    """`ascending`, `descending` hoặc rỗng, đúng giá trị của aria-sort."""


@dataclass(frozen=True)
class GroupNode:
    group: Group
    url: str
    rows: Page[Any] | None = None
    next_url: str = ""


class ListView(View):
    """Phần chung: tìm khai báo, kiểm quyền, đọc trạng thái từ URL."""

    scope = Scope.SITE
    definition: ListDefinition
    state: ListState

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        definition = find_list(kwargs.pop("key"))
        if definition is None:
            raise Http404
        if not definition.allows(request.user):
            raise PermissionDenied
        self.definition = definition
        self.state = ListState(definition, request.user, request.GET)
        return super().dispatch(request, *args, **kwargs)

    def page_of(self, items: QuerySet[Any], size: int = PAGE_SIZE) -> Page[Any]:
        shown = self.state.ordered(self.definition.for_display(items))
        return Paginator(shown, size).get_page(self.request.GET.get("page"))

    def group_url(self, path: list[str], page: int = 0) -> str:
        url = reverse("core:list_group", args=[self.definition.key])
        extra = [("g", value) for value in path] + ([("page", str(page))] if page else [])
        return "&".join(filter(None, [f"{url}?{self.state.query_string()}", urlencode(extra)]))

    def page_links(self, page: Page[Any], url_for: Callable[[int], str]) -> dict[str, str]:
        """Liên kết trang trước và trang sau; rỗng khi không có trang đó."""
        return {
            "previous_url": url_for(page.previous_page_number()) if page.has_previous() else "",
            "next_url": url_for(page.next_page_number()) if page.has_next() else "",
        }

    def nodes(self, items: QuerySet[Any], path: list[str]) -> dict[str, Any]:
        """Các nhóm của một cấp. Nhóm theo tài sản có hàng nghìn nhóm nên hiện từng phần."""
        groups = groups_of(self.definition, items, self.state.groups[len(path)])
        given = self.request.GET.get("from", "")
        start = int(given) if given.isascii() and given.isdigit() and len(given) < 9 else 0
        end = start + GROUPS_PER_PAGE
        hidden = max(0, len(groups) - end)
        return {
            "nodes": [
                GroupNode(group, self.group_url([*path, group.value]))
                for group in groups[start:end]
            ],
            "hidden_count": hidden,
            "more_url": f"{self.group_url(path)}&from={end}" if hidden else "",
        }

    def cards(self, items: QuerySet[Any], path: list[str]) -> tuple[Page[Any], str]:
        page = self.page_of(items, CARDS_PER_PAGE)
        more = self.group_url(path, page.next_page_number()) if page.has_next() else ""
        return page, more
