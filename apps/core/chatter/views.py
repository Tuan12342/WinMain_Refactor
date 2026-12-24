from __future__ import annotations

from typing import Any

from django import forms
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, Http404, HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import get_object_or_404, render
from django.views import View

from apps.core.forms import StyledFormMixin
from apps.core.models import Attachment, Comment, Follower
from apps.core.scope import Scope

from .files import ALLOWED, validate_upload
from .panel import accepts_files, build_panel
from .registry import find_chatter_model
from .scoping import view_permission


class CommentForm(StyledFormMixin):
    body = forms.CharField(
        label="Bình luận", max_length=5000, widget=forms.Textarea(attrs={"rows": 3})
    )


class AttachmentForm(StyledFormMixin):
    file = forms.FileField(
        label="Chọn file",
        max_length=255,
        validators=[validate_upload],
        widget=forms.ClearableFileInput(attrs={"accept": ",".join(ALLOWED)}),
    )


class ChatterView(View):
    """Mọi thao tác trả lại nguyên khối trao đổi để HTMX thay tại chỗ."""

    scope = Scope.SITE
    target: Any
    user: Any

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        model = find_chatter_model(kwargs.pop("kind"))
        if model is None:
            raise Http404
        if not request.user.has_perm(view_permission(model)):
            raise PermissionDenied
        manager: Any = model._default_manager
        self.user = request.user
        self.target = get_object_or_404(manager.all().visible_to(request.user), pk=kwargs.pop("pk"))
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest) -> HttpResponse:
        return self.show(show_all="all" in request.GET)

    def show(self, **context: Any) -> HttpResponse:
        panel = build_panel(self.target, self.request.user, **context)
        return render(self.request, "core/chatter/panel.html", panel)


class CommentView(ChatterView):
    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        form = CommentForm(request.POST)
        if not form.is_valid():
            return self.show(comment_form=form)
        Comment.objects.create(target=self.target, author=self.user, body=form.cleaned_data["body"])
        return self.show()


class FollowView(ChatterView):
    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        mine = Follower.objects.for_object(self.target).filter(user=self.user)
        if request.POST.get("follow") == "1":
            if not mine.exists():
                Follower.objects.bulk_create(
                    [Follower(target=self.target, user=self.user)], ignore_conflicts=True
                )
        else:
            mine.delete()
        return self.show()


class AttachmentCreateView(ChatterView):
    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        meta = self.target._meta
        if not request.user.has_perm(f"{meta.app_label}.change_{meta.model_name}"):
            raise PermissionDenied
        form = AttachmentForm(request.POST, request.FILES)
        valid = form.is_valid()
        with transaction.atomic():
            # Giữ khoá bản ghi để trạng thái không đổi giữa lúc kiểm và lúc ghi file.
            manager: Any = type(self.target)._default_manager
            manager.select_for_update().filter(pk=self.target.pk).first()
            self.target = get_object_or_404(manager.all().visible_to(self.user), pk=self.target.pk)
            if not accepts_files(self.target):
                # Trạng thái vừa đổi ở phiên khác: khối trao đổi mới không còn ô đính kèm.
                return self.show()
            if not valid:
                return self.show(attachment_form=form)
            upload = form.cleaned_data["file"]
            Attachment.objects.create(
                target=self.target,
                file=upload,
                name=upload.name,
                size=upload.size,
                uploaded_by=self.user,
            )
        return self.show()


class AttachmentDownloadView(View):
    scope = Scope.SITE

    def get(self, request: HttpRequest, pk: int) -> FileResponse:
        attachment = get_object_or_404(Attachment.objects.visible_to(request.user), pk=pk)
        # Luôn tải về, không mở trong trang: file là nội dung của người dùng.
        return FileResponse(
            attachment.file.open("rb"),
            as_attachment=True,
            filename=attachment.name,
            content_type="application/octet-stream",
        )
