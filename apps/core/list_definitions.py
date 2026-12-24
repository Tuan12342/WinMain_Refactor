from __future__ import annotations

from apps.accounts.models import User

from .lists.definition import Column, GroupBy, ListDefinition, register_list
from .lists.filters import ListFilterSet, choice_filter, text_filter
from .models import ExportLog


class ExportLogFilterSet(ListFilterSet):
    user = choice_filter(
        "user", "Người xuất", User.objects.order_by("last_name", "first_name", "username")
    )
    title = text_filter("title", "Nội dung")


register_list(
    ListDefinition(
        key="export-logs",
        model=ExportLog,
        title="Nhật ký xuất file",
        noun="lần xuất",
        columns=(
            Column("title", "Nội dung", "title"),
            Column("user", "Người xuất", "user__username"),
            Column("exported_at", "Thời điểm", "exported_at", "datetime"),
            Column("row_count", "Số dòng", "row_count", "number"),
            Column("detail", "Điều kiện"),
        ),
        filterset=ExportLogFilterSet,
        search=("title", "detail", "user__username"),
        group_bys=(
            GroupBy("user", "Người xuất", "user"),
            GroupBy("title", "Nội dung", "title"),
            GroupBy("month", "Tháng", "exported_at", kind="month"),
        ),
        date_fields={"exported_at": "Thời điểm"},
        select_related=("user",),
        default_sort="-exported_at",
        row_template="core/export_log_row.html",
    )
)
