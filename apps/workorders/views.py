from __future__ import annotations

import mimetypes
from typing import Any, NoReturn

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import (
    FileResponse,
    Http404,
    HttpRequest,
    HttpResponse,
    HttpResponseBase,
    QueryDict,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView

from apps.assets.services import lock_asset_tree
from apps.core.scope import Scope
from apps.core.stale import merge_stale, stale_message

from .changes import OrderEdit
from .detail_context import TABS, detail_context, detail_queryset
from .field_locks import locked_fields
from .forms import WorkOrderDraftForm, WorkOrderForm
from .models import WorkOrder
from .notifications import MailProblem, notify_work_order
from .services import lock_work_order
from .transitions import apply

SAVE = "save"
NOTIFY = "notify"
"""Lưu phiếu rồi gửi email thông báo, để thư tới đúng người vừa chọn."""


class WorkOrderCreateView(PermissionRequiredMixin, CreateView):  # type: ignore[type-arg]
    permission_required = "workorders.add_workorder"
    scope = Scope.SITE
    form_class = WorkOrderDraftForm
    template_name = "workorders/create.html"

    def get_form_kwargs(self) -> dict[str, Any]:
        return super().get_form_kwargs() | {"user": self.request.user}

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return super().get_context_data(
            back_url=reverse("core:list", args=["work-orders"]), **kwargs
        )

    def form_valid(self, form: Any) -> HttpResponse:
        try:
            order = form.save()
        except ValidationError as error:
            form.add_error(None, error)
            return self.form_invalid(form)
        messages.success(self.request, f"Đã tạo phiếu {order.code}.")
        return redirect("workorders:detail", order.pk)


class WorkOrderDetailView(View):
    """Form phiếu. POST lưu các ô đang nhập; có `action` thì lưu xong chuyển trạng thái.

    Lưu và chuyển nằm trong một transaction: chuyển không được thì cũng không lưu.
    """

    scope = Scope.SITE
    user: Any
    clashes: list[str]

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perm("workorders.view_workorder"):
            raise PermissionDenied
        self.user = request.user
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        order = get_object_or_404(detail_queryset(self.user), pk=pk)
        return self.show(order, self.make_form(order), request.GET.get("tab", ""))

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        action = request.POST.get("action", SAVE)
        tab = request.POST.get("tab", "")
        form: WorkOrderForm | None = None
        problems: list[str] = []
        try:
            with transaction.atomic():
                # Người khác không đổi vị trí tài sản được trong lúc phiếu đang gắn dự án.
                lock_asset_tree()
                order = lock_work_order(pk, self.user)
                data: QueryDict = request.POST
                if stale := data.get("version") != order.updated_at.isoformat():
                    data, self.clashes = merge_stale(data, self.make_form(order))
                form = self.make_form(order, data)
                if form is None and action in {SAVE, NOTIFY}:
                    raise PermissionDenied
                if form is not None:
                    edit = OrderEdit(order, form)
                    valid = form.is_valid()
                else:
                    edit, valid = None, True
                if stale:
                    self.refuse_stale(order, form)
                if valid:
                    if edit is not None:
                        edit.save()
                    if action not in {SAVE, NOTIFY}:
                        order = apply(order, action, by=self.user)
        except WorkOrder.DoesNotExist as error:
            raise Http404 from error
        except ValidationError as error:
            problems, valid = error.messages, False
        if valid:
            self.report(action, order)
            url = reverse("workorders:detail", args=[pk])
            return redirect(f"{url}?tab={tab}" if tab in TABS else url)
        # Bản trong transaction đã bị form ghi đè, nên đọc lại để hiện đúng dữ liệu đang lưu.
        order = get_object_or_404(detail_queryset(self.user), pk=pk)
        return self.show(order, form, tab, problems)

    def report(self, action: str, order: WorkOrder) -> None:
        """Báo việc vừa làm xong; đã ra ngoài transaction nên gửi email ở đây."""
        if action not in {SAVE, NOTIFY}:
            messages.success(self.request, f"Phiếu chuyển sang “{order.status}”.")
            return
        messages.success(self.request, "Đã lưu phiếu.")
        if action == NOTIFY:
            try:
                count = notify_work_order(detail_queryset(self.user).get(pk=order.pk))
            except MailProblem as problem:
                messages.error(self.request, str(problem))
            else:
                messages.success(self.request, f"Đã gửi email cho {count} người.")

    def make_form(self, order: WorkOrder, data: Any = None) -> Any:
        """None khi người xem không có quyền sửa phiếu."""
        if not self.user.has_perm("workorders.change_workorder"):
            return None
        given: dict[str, Any] = {}
        if data is not None:
            shown = shown_fields(self.request)
            given = {"data": data, "files": self.request.FILES, "shown": shown}
        form: Any = WorkOrderForm(instance=order, user=self.user, **given)
        form.version = order.updated_at.isoformat()
        return form

    def refuse_stale(self, order: WorkOrder, form: WorkOrderForm | None) -> NoReturn:
        message = "Phiếu vừa được người khác sửa, nên chưa lưu gì."
        if form is not None:
            message = stale_message(message, form, self.clashes)
        shown = shown_fields(self.request)
        locked = locked_fields(order.status.code)
        base = WorkOrderForm.base_fields
        lost = [str(base[name].label) for name in base if name in shown & locked]
        if form is not None and lost:
            message += (
                f" Phiếu đã sang “{order.status}” nên các ô sau bị khoá, "
                f"giá trị bạn nhập không dùng được: {', '.join(lost)}."
            )
        raise ValidationError(message)

    def show(
        self, order: WorkOrder, form: Any, tab: str, problems: list[str] | None = None
    ) -> HttpResponse:
        context = detail_context(order, form, self.user, tab, problems or [])
        return render(self.request, "workorders/detail.html", context)


def shown_fields(request: HttpRequest) -> set[str]:
    """Các ô có trên trang người dùng vừa gửi, theo ô `shown` của form."""
    return set(request.POST.get("shown", "").split(","))


class WorkOrderImageView(View):
    scope = Scope.SITE

    def get(self, request: HttpRequest, pk: int) -> FileResponse:
        if not request.user.has_perm("workorders.view_workorder"):
            raise PermissionDenied
        order = get_object_or_404(WorkOrder.objects.visible_to(request.user), pk=pk)
        if not order.image:
            raise Http404
        # Lúc tải lên đã kiểm và chỉ nhận ảnh, nên hiện thẳng trong trang được.
        kind = mimetypes.guess_type(str(order.image.name))[0] or "application/octet-stream"
        response = FileResponse(order.image.open("rb"), content_type=kind)
        response["Cache-Control"] = "private, max-age=0"
        return response
