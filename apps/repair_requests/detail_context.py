"""Dữ liệu cho trang yêu cầu."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet
from django.urls import reverse

from apps.core.stale import original_values
from apps.workorders.models import WorkOrder
from apps.workorders.notifications import mail_problem

from .actions import available, can_resolve
from .forms import RESOLVER_FIELDS
from .lines import make_panel
from .models import RepairRequest
from .states import State


def detail_queryset(user: Any) -> QuerySet[RepairRequest]:
    return RepairRequest.objects.visible_to(user).select_related(
        "asset__importance",
        "error_type",
        "priority",
        "detected_by",
        "assignee",
        "created_by",
    )


def detail_context(req: RepairRequest, form: Any, user: Any, problems: list[str]) -> dict[str, Any]:
    wrong = form is not None and form.is_bound
    actions = available(req, user)
    return {
        "object": req,
        "record": req,
        "form": form,
        "problems": [*problems, *(form.non_field_errors() if wrong else [])],
        "version": form.version if form is not None else req.updated_at.isoformat(),
        "original": original_values(form),
        "actions": {
            place: [item for item in actions if item.placement == place]
            for place in ("main", "side", "more")
        },
        "order": linked_order(req, user),
        "related_assets": req.related_assets.all().visible_to(user),  # type: ignore[attr-defined]
        # Người gửi đang soạn nháp thì phần giải quyết chỉ toàn ô trống.
        "shows_resolution": req.state != State.DRAFT
        or can_resolve(user)
        or any(getattr(req, name) for name in RESOLVER_FIELDS),
        "panel": make_panel(req, user),
        "mail_problem": mail_problem(),
        "back_url": reverse("core:list", args=["repair-requests"]),
    }


def linked_order(req: RepairRequest, user: Any) -> WorkOrder | None:
    """Phiếu có thể đã chuyển sang tài sản của Site khác; khi đó không hiện."""
    if not user.has_perm("workorders.view_workorder"):
        return None
    orders = WorkOrder.objects.visible_to(user).filter(repair_request=req)
    return orders.select_related("status").first()
