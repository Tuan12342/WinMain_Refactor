"""Chuyển trạng thái từ thẻ kanban, bằng kéo thả hoặc bằng menu trên thẻ."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.views import View

from apps.catalogs.models import WorkOrderStatus
from apps.core.lists.definition import find_list
from apps.core.scope import Scope
from apps.core.templatetags.lists import render_card

from .models import WorkOrder
from .transition_table import TRANSITIONS, Transition
from .transitions import apply, available_from, find_transition


def card_extra(order: WorkOrder, user: Any) -> dict[str, Any]:
    return {"transitions": available_from(order.status.code, user)}


def reachable_columns(user: Any, shown: list[Any]) -> list[Any]:
    """Khoá chính của các trạng thái mà `user` chuyển tới được từ những cột đang hiện."""
    statuses = list(WorkOrderStatus.objects.all())
    codes = {str(status.pk): status.code for status in statuses}
    targets = {
        transition.target
        for value in shown
        if value in codes
        for transition in available_from(codes[value], user)
    }
    return [status.pk for status in statuses if status.code in targets]


class CardMoveView(View):
    """Trả JSON: `card` là thẻ mới; `confirm` là câu phải hỏi trước; `error` là lý do từ chối.

    `source` là cột mà người dùng đang thấy thẻ. Phiếu đã sang trạng thái khác thì từ chối,
    nếu không cùng một cột đích có thể ứng với hành động khác.
    """

    scope = Scope.SITE
    http_method_names = ["post"]

    def post(self, request: HttpRequest, pk: int) -> JsonResponse:
        user: Any = request.user
        if not user.has_perm("workorders.view_workorder"):
            raise PermissionDenied
        orders = WorkOrder.objects.visible_to(user).select_related("status")
        order = get_object_or_404(orders, pk=pk)
        if request.POST.get("source") != str(order.status.pk):
            return refuse(f"Phiếu {order.code} đã chuyển sang “{order.status}”. Tải lại trang.")
        transition = self.wanted(request, order)
        if transition is None:
            target = self.target(request)
            return refuse(f"Không chuyển phiếu từ “{order.status}” sang “{target}” được.")
        if not user.has_perm(transition.permission(order.status.code)):
            return refuse(f"Bạn không có quyền “{transition.label}”.", status=403)
        if transition.confirm and request.POST.get("confirmed") != "1":
            question = f"{transition.label} {order.code}? {transition.confirm}"
            return JsonResponse({"confirm": question})
        try:
            apply(order, transition.key, by=user)
        except ValidationError as error:
            return refuse(f"{order.code}: {' '.join(error.messages)}")
        except PermissionDenied as error:
            return refuse(str(error), status=403)
        definition = find_list("work-orders")
        assert definition is not None  # noqa: S101
        fresh = orders.select_related(*definition.select_related).get(pk=pk)
        return JsonResponse(
            {
                "card": render_card(definition, fresh, user),
                "column": str(fresh.status.pk),
                "message": f"{fresh.code} chuyển sang “{fresh.status}”.",
            }
        )

    def wanted(self, request: HttpRequest, order: WorkOrder) -> Transition | None:
        if key := request.POST.get("action"):
            found = TRANSITIONS.get(key)
            if found is None or order.status.code not in found.sources:
                raise Http404
            return found
        return find_transition(order.status.code, self.target(request).code)

    def target(self, request: HttpRequest) -> WorkOrderStatus:
        value = request.POST.get("target", "")
        if not (value.isascii() and value.isdigit() and len(value) < 19):
            raise Http404
        return get_object_or_404(WorkOrderStatus, pk=value)


def refuse(message: str, status: int = 409) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)
