from __future__ import annotations

from typing import Any

from django.http import Http404, HttpRequest, HttpResponseBase
from django.shortcuts import render

from .base_view import Header, ListView
from .grouping import narrow


class ListGroupView(ListView):
    """Phần bên trong một nhóm, nạp bằng HTMX khi người dùng mở nhóm."""

    def get(self, request: HttpRequest) -> HttpResponseBase:
        state, definition = self.state, self.definition
        path = [value.replace("\0", "") for value in request.GET.getlist("g")]
        kanban = definition.group_by(definition.kanban_group) if state.view == "kanban" else None
        levels = [kanban] if kanban else state.groups
        # Không có đường dẫn thì chỉ hợp lệ khi xin phần tiếp theo của cấp ngoài cùng.
        if len(path) > len(levels) or not (path or (state.groups and "from" in request.GET)):
            raise Http404
        items = state.queryset()
        for level, value in zip(levels, path, strict=False):
            items = narrow(items, level, value)
        context: dict[str, Any] = {"definition": definition}
        if kanban and path:
            context["rows"], context["next_url"] = self.cards(items, path)
            return render(request, "core/lists/cards.html", context)
        if len(path) < len(levels):
            context |= self.nodes(items, path)
            return render(request, "core/lists/groups.html", context)
        page = self.page_of(items)
        context |= {
            "rows": page,
            "headers": [
                Header(column.label, column.kind)
                for column in definition.table_columns_for(request.user)
            ],
            **self.page_links(page, lambda number: self.group_url(path, number)),
            "in_group": True,
        }
        return render(request, "core/lists/table.html", context)
