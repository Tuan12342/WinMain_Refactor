"""Cây tài sản. Mỗi lần chỉ tải một cấp; tìm kiếm thì trả danh sách phẳng kèm đường dẫn."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views import View

from apps.core.crud.listing import query_text, search
from apps.core.scope import Scope

from .models import Asset
from .scoping import sees_all_sites, site_root_paths, visible_assets

PAGE = 200
MAX_FOUND = 100


@dataclass(frozen=True)
class Node:
    asset: Asset
    place: str = ""
    """Đường dẫn phía trên, chỉ hiện khi nút đứng ngoài chỗ của nó trong cây."""

    @property
    def branch_url(self) -> str:
        return reverse("assets:branch", args=[self.asset.pk]) if self.asset.numchild else ""


class TreeView(View):
    scope = Scope.SITE
    user: Any

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perm("assets.view_asset"):
            raise PermissionDenied
        self.user = request.user
        return super().dispatch(request, *args, **kwargs)


class AssetTreeView(TreeView):
    def get(self, request: HttpRequest) -> HttpResponse:
        query = query_text(request)
        context: dict[str, Any] = {
            "query": query,
            "list_url": reverse("core:list", args=["assets"]),
            "create_url": reverse("assets:create")
            if request.user.has_perm("assets.add_asset")
            else "",
        }
        if query:
            found = search(
                visible_assets(self.user), ("name", "code", "extra_code", "serial"), query
            )
            rows = found.select_related("status")[:MAX_FOUND]
            context |= {
                "found": [Node(asset, asset.parent_name) for asset in rows],
                "found_count": found.count(),
                "max_found": MAX_FOUND,
            }
        else:
            context["nodes"] = self.roots()
        return render(request, "assets/tree.html", context)

    def roots(self) -> list[Node]:
        """Người thuộc nhiều Site thấy mỗi gốc Site là một nút trên cùng."""
        assets = visible_assets(self.user).select_related("status")
        if sees_all_sites(self.user):
            return [Node(asset) for asset in assets.filter(depth=1)]
        shown = assets.filter(path__in=site_root_paths(self.user))
        return [Node(asset, asset.parent_name) for asset in shown]


class AssetBranchView(TreeView):
    """Các tài sản nằm ngay dưới một tài sản."""

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        parent = get_object_or_404(visible_assets(self.user), pk=pk)
        tree: Any = Asset.objects
        children: QuerySet[Asset] = tree.get_children(parent).select_related("status")
        given = request.GET.get("from", "")
        start = int(given) if given.isascii() and given.isdigit() and len(given) < 9 else 0
        rows = list(children[start : start + PAGE + 1])
        more = f"{reverse('assets:branch', args=[pk])}?from={start + PAGE}"
        context = {
            "nodes": [Node(asset) for asset in rows[:PAGE]],
            "is_more": start > 0 and bool(rows),
            "more_url": more if len(rows) > PAGE else "",
        }
        return render(request, "assets/tree_nodes.html", context)
