from __future__ import annotations

from typing import Any

from django.db.models import Q

from apps.core.chatter.registry import register_chatter
from apps.core.imports.spec import ImportSpec, register_import
from apps.core.lists.definition import Column, GroupBy, ListDefinition, Preset, register_list

from .filters import RepairRequestFilterSet
from .forms import RepairRequestDraftForm
from .models import RepairRequest
from .states import State


def state_labels(values: list[Any]) -> dict[Any, str]:
    return {state.value: str(state.label) for state in State if state.value in values}


register_list(
    ListDefinition(
        key="repair-requests",
        model=RepairRequest,
        title="Yêu cầu sửa chữa",
        noun="yêu cầu",
        columns=(
            Column("name", "Tên", "name"),
            Column("state_badge", "Tình trạng", "state", "badge"),
            Column("asset.name", "Tài sản", "asset__name"),
            Column("detail", "Nội dung bất thường"),
            Column("error_type", "Loại lỗi", "error_type__name"),
            Column("arising_at", "Ngày phát sinh", "arising_at", "datetime"),
            Column("detected_by", "Người phát hiện", "detected_by__name"),
            Column("assignee", "Người giải quyết", "assignee__name"),
        ),
        filterset=RepairRequestFilterSet,
        search=("name", "code", "asset__code", "asset__name"),
        group_bys=(
            GroupBy("arising_month", "Ngày phát sinh", "arising_at", kind="month"),
            GroupBy("detected_by", "Người phát hiện", "detected_by"),
            GroupBy("error_type", "Loại lỗi/mảng bảo trì", "error_type"),
            GroupBy("state", "Tình trạng", "state", labels=state_labels),
            GroupBy("asset", "Tài sản", "asset"),
        ),
        presets={
            "waiting": Preset("Chờ duyệt", lambda user: Q(state=State.NEW)),
            "mine": Preset(
                "Tôi gửi", lambda user: Q(created_by=user.pk) | Q(detected_by__user=user.pk)
            ),
            "assigned": Preset("Giao cho tôi", lambda user: Q(assignee__user=user.pk)),
        },
        date_fields={"arising_at": "Ngày phát sinh", "created_at": "Ngày tạo"},
        select_related=("asset", "error_type", "detected_by", "assignee"),
        default_sort="-arising_at",
        detail_url="repair_requests:detail",
        create_url_name="repair_requests:create",
        row_template="repair_requests/row.html",
        chart_group="arising_month",
        chart_title="Số yêu cầu theo ngày phát sinh",
    )
)

register_chatter(RepairRequest)

register_import(
    ImportSpec(
        key="repair-requests",
        title="yêu cầu nháp",
        permission="repair_requests.add_repairrequest",
        form_class=RepairRequestDraftForm,
        back_url_name="core:list",
        back_url_key="repair-requests",
        note="Mỗi dòng thành một bản nháp, mở ra để gửi. "
        "Ở cột Tài sản, ghi mã hoặc tên đầy đủ (Cha / Con).",
    )
)
