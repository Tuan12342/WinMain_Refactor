from __future__ import annotations

from typing import Any, NoReturn

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView

from apps.accounts.models import Employee
from apps.assets.services import lock_asset_tree
from apps.core.chatter.services import record_changes, snapshot
from apps.core.files import delete_files
from apps.core.models import Attachment
from apps.core.scope import Scope
from apps.core.stale import locked_meanwhile, merge_stale, stale_message
from apps.workorders.changes import log_related, related_ids

from .actions import CREATE_ORDER
from .detail_context import detail_context, detail_queryset
from .forms import RepairRequestCreateForm, RepairRequestForm
from .models import RepairRequest
from .services import RUN, lock_request, submit

SAVE = "save"
STALE = "Yêu cầu vừa được người khác sửa, nên chưa lưu gì."


class RepairRequestCreateView(PermissionRequiredMixin, CreateView):  # type: ignore[type-arg]
    """Màn hình "Gửi yêu cầu": gửi ngay, hoặc để lại bản nháp."""

    permission_required = "repair_requests.add_repairrequest"
    scope = Scope.SITE
    form_class = RepairRequestCreateForm
    template_name = "repair_requests/create.html"

    def get_form_kwargs(self) -> dict[str, Any]:
        return super().get_form_kwargs() | {"user": self.request.user}

    def get_initial(self) -> dict[str, Any]:
        # Không có hồ sơ nhân viên thì để trống, người gửi tự chọn.
        me = Employee.objects.filter(user=self.request.user.pk, active=True).first()
        return {"arising_at": timezone.now(), "detected_by": me}

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        back_url = reverse("core:list", args=["repair-requests"])
        return super().get_context_data(back_url=back_url, **kwargs)

    def form_valid(self, form: Any) -> HttpResponse:
        sends = self.request.POST.get("action") != SAVE
        user: Any = self.request.user
        written: list[str] = []
        try:
            with transaction.atomic():
                req = form.save()
                if sends:
                    submit(req, by=user)
                for upload in form.uploads:
                    saved = Attachment.objects.create(
                        target=req,
                        file=upload,
                        name=upload.name,
                        size=upload.size,
                        uploaded_by=user,
                    )
                    written.append(str(saved.file.name))
        except Exception as error:
            # Transaction huỷ được dòng trong DB nhưng không huỷ được file đã ghi ra đĩa.
            delete_files(written)
            if not isinstance(error, ValidationError):
                raise
            form.add_error(None, error.messages)
            return self.form_invalid(form)
        messages.success(self.request, "Đã gửi yêu cầu." if sends else "Đã lưu bản nháp.")
        return redirect("repair_requests:detail", req.pk)

    def form_invalid(self, form: Any) -> HttpResponse:
        if self.request.FILES and "attachments" not in form.errors:
            form.add_error("attachments", "Form có lỗi nên file chưa được giữ. Chọn lại file.")
        return super().form_invalid(form)


class RepairRequestDetailView(View):
    """Trang yêu cầu. Người gửi và người giải quyết dùng chung, khác nhau ở các ô được mở.

    POST lưu các ô đang nhập; có `action` thì lưu xong chuyển trạng thái, trong một transaction.
    """

    scope = Scope.SITE
    user: Any
    clashes: list[str]

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perm("repair_requests.view_repairrequest"):
            raise PermissionDenied
        self.user = request.user
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        req = get_object_or_404(detail_queryset(self.user), pk=pk)
        return self.show(req, self.make_form(req))

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        action = request.POST.get("action", SAVE)
        get_object_or_404(RepairRequest.objects.visible_to(self.user), pk=pk)
        if not self.user.has_perm("repair_requests.change_repairrequest"):
            raise PermissionDenied
        form: Any = None
        problems: list[str] = []
        result: Any = None
        try:
            with transaction.atomic():
                lock_asset_tree()
                req = lock_request(pk, self.user)
                data: QueryDict = request.POST
                if stale := data.get("version") != req.updated_at.isoformat():
                    data, self.clashes = merge_stale(data, self.make_form(req))
                form = self.make_form(req, data)
                before = snapshot(req, form.fields) if form else {}
                related = related_ids(req)
                valid = form is None or form.is_valid()
                if stale:
                    self.refuse_stale(req, form)
                if form is None and action == SAVE:
                    raise ValidationError(f"Yêu cầu đang ở “{req.state_badge}” nên đã khoá.")
                if valid:
                    if form is not None and form.has_changed():
                        self.save(form, before, related)
                    if action != SAVE:
                        result = self.run(req, action)
        except RepairRequest.DoesNotExist as error:
            raise Http404 from error
        except ValidationError as error:
            problems, valid = error.messages, False
        if valid:
            self.report(action, pk, result)
            return redirect("repair_requests:detail", pk)
        # Bản trong transaction đã bị form ghi đè, nên đọc lại để hiện đúng dữ liệu đang lưu.
        req = get_object_or_404(detail_queryset(self.user), pk=pk)
        return self.show(req, form, problems)

    def save(self, form: Any, before: dict[str, str], related: set[int]) -> None:
        # Chỉ xét ô đã đổi; tài sản liên quan ghi riêng vì không được nêu tên.
        names = [name for name in form.changed_data if name != "related_assets"]
        req = form.save()
        record_changes(req, before, snapshot(req, names), self.user)
        log_related(req, related, self.user)

    def run(self, req: RepairRequest, action: str) -> Any:
        if action not in RUN:
            raise ValidationError("Không có hành động này.")
        return RUN[action](req, by=self.user)

    def report(self, action: str, pk: int, result: Any) -> None:
        if action == SAVE:
            text = "Đã lưu yêu cầu."
        elif action == CREATE_ORDER.key:
            text = f"Đã tạo phiếu {result.code}."
        else:
            text = f"Yêu cầu chuyển sang “{RepairRequest.objects.get(pk=pk).state_badge}”."
        messages.success(self.request, text)

    def make_form(self, req: RepairRequest, data: Any = None) -> Any:
        """None khi người xem không sửa được ô nào."""
        if not self.user.has_perm("repair_requests.change_repairrequest"):
            return None
        form: Any = RepairRequestForm(data, instance=req, user=self.user)
        form.version = req.updated_at.isoformat()
        return form if form.fields else None

    def refuse_stale(self, req: RepairRequest, form: Any) -> NoReturn:
        message = STALE if form is None else stale_message(STALE, form, self.clashes)
        open_names = set(form.fields) if form else set()
        if lost := locked_meanwhile(self.request.POST, RepairRequestForm, open_names):
            message += (
                f" Yêu cầu đã sang “{req.state_badge}” nên các ô sau bị khoá, "
                f"giá trị bạn nhập không dùng được: {', '.join(lost)}."
            )
        raise ValidationError(message)

    def show(
        self, req: RepairRequest, form: Any, problems: list[str] | None = None
    ) -> HttpResponse:
        context = detail_context(req, form, self.user, problems or [])
        return render(self.request, "repair_requests/detail.html", context)
