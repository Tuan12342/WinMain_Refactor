from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponseBase
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.core.imports.spec import find_import
from apps.core.models import SavedFilter

from .bars import bars_of
from .base_view import GroupNode, Header, ListView
from .chips import chips_of
from .definition import Column
from .grouping import groups_of, narrow, with_empty_groups
from .state import ListState
from .tabs import current_tab, offered_tabs, tabs_of, wider_link
from .timeline import MAX_SERIES, series_keys


class ListPageView(ListView):
    def get(self, request: HttpRequest) -> HttpResponseBase:
        state, definition = self.state, self.definition
        if not request.GET and (saved := self.default_filter()):
            return redirect(f"{definition.url}?{ListState.from_saved(saved, request.user)}")
        # Form GET gửi cả ô trống; chuyển về URL gọn để dễ gửi cho người khác.
        if any(not value for _, values in request.GET.lists() for value in values):
            return redirect(state.url(**state.rejected))

        items = state.queryset()
        saved_filters = SavedFilter.objects.visible_to(request.user)
        tab = current_tab(state) or ""
        form = state.filterset.form
        inline = definition.inline_filters
        context: dict[str, Any] = {
            "definition": definition,
            "state": state,
            "total": items.count(),
            "headers": list(self.headers()),
            "tabs": [
                (label, state.url(view=key), key == state.view)
                for key, label in definition.views.items()
            ]
            + [(label, reverse(name), False) for label, name in definition.other_views.items()],
            "quick_tabs": tabs_of(state),
            "wider": wider_link(state),
            "tab_label": definition.quick_tabs[tab].label if tab else "",
            "chips": chips_of(state, without_preset=tab),
            "clear_url": f"{definition.url}?view={state.view}{f'&preset={tab}' if tab else ''}",
            "inline_fields": [form[name] for name in inline],
            "other_fields": [field for field in form if field.name not in inline],
            "presets": [
                (preset.label, state.url(preset=[*state.presets, key], group=self.group_for(key)))
                for key, preset in definition.presets.items()
                if key not in state.presets and key not in offered_tabs(state)
            ],
            "group_levels": list(self.group_levels()),
            "saved_filters": saved_filters.filter(list_key=definition.key),
            "export_url": self.export_url(),
            "import_url": self.import_url(),
            "create_url": self.create_url(),
        }
        context |= getattr(self, f"{state.view}_context")(items)
        return render(request, "core/lists/page.html", context)

    def default_filter(self) -> SavedFilter | None:
        mine = SavedFilter.objects.visible_to(self.request.user)
        return mine.filter(list_key=self.definition.key, is_default=True).first()

    def group_for(self, preset: str) -> str:
        """Bộ lọc sẵn có kiểu nhóm riêng thì bật kèm, trừ khi người dùng đang tự nhóm."""
        own = self.definition.presets[preset].group
        return ",".join(group.key for group in self.state.groups) or own

    def group_levels(self) -> Iterator[tuple[int, str]]:
        """Ba ô chọn kiểu nhóm: số thứ tự và kiểu đang chọn."""
        chosen = [group.key for group in self.state.groups]
        for index in range(3):
            yield index + 1, chosen[index] if index < len(chosen) else ""

    def export_url(self) -> str:
        url = reverse("core:list_export", args=[self.definition.key])
        return f"{url}?{self.state.query_string()}"

    def import_url(self) -> str:
        spec = find_import(self.definition.key)
        if spec is None or not self.request.user.has_perm(spec.permission):
            return ""
        return reverse("core:import", args=[spec.key])

    def create_url(self) -> str:
        name = self.definition.create_url_name
        return reverse(name) if name and self.definition.allows(self.request.user, "add") else ""

    def headers(self) -> Iterator[Header]:
        for column in self.definition.table_columns_for(self.request.user):
            yield self.header(column)

    def header(self, column: Column) -> Header:
        if not column.sort or self.state.groups:
            return Header(column.label, column.kind)
        direction = {column.key: "ascending", f"-{column.key}": "descending"}.get(
            self.state.sort, ""
        )
        target = f"-{column.key}" if direction == "ascending" else column.key
        return Header(column.label, column.kind, self.state.url(sort=target), direction)

    def list_context(self, items: QuerySet[Any]) -> dict[str, Any]:
        if self.state.groups:
            return self.nodes(items, [])
        return self.table_context(items)

    def table_context(self, items: QuerySet[Any]) -> dict[str, Any]:
        page = self.page_of(items)
        base = self.state.url()
        return {
            "rows": page,
            **self.page_links(page, lambda number: f"{base}&page={number}"),
        }

    def kanban_context(self, items: QuerySet[Any]) -> dict[str, Any]:
        by = self.definition.group_by(self.definition.kanban_group)
        assert by is not None  # noqa: S101 (lỗi khai báo, không phải dữ liệu vào)
        columns = []
        groups = groups_of(self.definition, items, by, with_totals=False)
        if self.definition.kanban_targets is not None:
            groups = with_empty_groups(
                self.definition,
                by,
                groups,
                self.definition.kanban_targets(self.request.user, [g.value for g in groups]),
            )
        for group in groups:
            page, more = self.cards(narrow(items, by, group.value), [group.value])
            columns.append(GroupNode(group, "", page, more))
        return {"columns": columns}

    def calendar_context(self, items: QuerySet[Any]) -> dict[str, Any]:
        source = self.definition.calendar
        assert source is not None  # noqa: S101
        url = reverse("core:list_events", args=[self.definition.key])
        undated = items.filter(**{f"{source.start}__isnull": True}).count()
        return {"events_url": f"{url}?{self.state.query_string()}", "undated": undated}

    def chart_context(self, items: QuerySet[Any]) -> dict[str, Any]:
        if self.definition.timeline is not None:
            return self.timeline_context(items)
        return bars_of(self.state, items)

    def timeline_context(self, items: QuerySet[Any]) -> dict[str, Any]:
        """Bảng dưới biểu đồ có cùng bộ lọc, phân trang như danh sách."""
        assert self.definition.timeline is not None  # noqa: S101
        url = reverse("core:list_timeline", args=[self.definition.key])
        crowded = len(series_keys(self.definition.timeline, items)) > MAX_SERIES
        return self.table_context(items) | {
            "timeline_url": "" if crowded else f"{url}?{self.state.query_string()}",
            "max_series": MAX_SERIES,
        }
