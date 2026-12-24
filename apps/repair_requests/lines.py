"""Bảng vật tư của yêu cầu. Nhập cần quyền lẻ `wor_enter_parts`."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpRequest, HttpResponseBase
from django.shortcuts import get_object_or_404
from django.urls import reverse

from apps.core.lines.section import LinePanel, LineSection
from apps.core.lines.views import LineActions, LineListActions, LineOwnerView
from apps.core.lists.definition import Column
from apps.core.scope import Scope

from .forms import RequestPartForm
from .models import RepairRequest
from .services import check_unlocked, lock_request
from .states import is_locked

ENTER_PARTS = "accounts.wor_enter_parts"
PARTS = LineSection(
    "parts",
    "Vật tư",
    "vật tư",
    RequestPartForm,
    (
        Column("part", "Vật tư"),
        Column("quantity", "SL", kind="money"),
        Column("uom", "ĐVT"),
        Column("price", "Giá", kind="money"),
    ),
    lambda lines: lines.select_related("part", "uom"),
    "part",
    ("uom", "price"),
)


def may_enter_parts(user: Any) -> bool:
    return bool(user.has_perms(["repair_requests.change_repairrequest", ENTER_PARTS]))


def make_panel(req: RepairRequest, user: Any, **options: Any) -> LinePanel:
    can_edit = may_enter_parts(user) and not is_locked("parts", req.state)
    url = reverse("repair_requests:lines", args=[req.pk, PARTS.key])
    return LinePanel(PARTS, req, url, can_edit, can_delete=can_edit, **options)


class RequestPartView(LineOwnerView):
    scope = Scope.SITE
    sections = {PARTS.key: PARTS}
    owner: RepairRequest

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perm("repair_requests.view_repairrequest"):
            raise PermissionDenied
        self.user = request.user
        found = RepairRequest.objects.visible_to(self.user)
        self.owner = get_object_or_404(found, pk=kwargs.pop("pk"))
        if request.method == "POST" and not may_enter_parts(self.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def lock(self, key: str) -> None:
        try:
            self.owner = lock_request(self.owner.pk, self.user)
        except RepairRequest.DoesNotExist as error:
            raise Http404 from error
        check_unlocked(self.owner, key)

    def make_panel(self, key: str, **options: Any) -> LinePanel:
        return make_panel(self.owner, self.user, **options)


class LineListView(LineListActions, RequestPartView):
    pass


class LineView(LineActions, RequestPartView):
    pass
