"""Trang của một tài sản: thêm, sửa, xoá, đổi vị trí."""

from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView
from django_htmx.http import HttpResponseClientRedirect

from apps.core.scope import Scope
from apps.core.stale import merge_stale, stale_message

from .action_forms import RelocateForm
from .asset_forms import AssetCreateForm, AssetForm
from .detail_context import TABS, detail_context, detail_queryset
from .models import Asset
from .relocation import branch_size, relocate
from .scoping import visible_assets
from .services import delete_asset, lock_asset_tree, reread_asset

STALE = "Tài sản vừa được người khác sửa, nên chưa lưu gì."


class AssetView(View):
    """Phần chung: tìm tài sản trong phạm vi, kiểm quyền xem và quyền của thao tác."""

    scope = Scope.SITE
    permission = "assets.view_asset"
    asset: Asset
    user: Any

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        if not request.user.has_perms({"assets.view_asset", self.permission}):
            raise PermissionDenied
        self.user = request.user
        self.asset = get_object_or_404(visible_assets(self.user), pk=kwargs.pop("pk"))
        return super().dispatch(request, *args, **kwargs)

    def require(self, permission: str) -> None:
        if not self.user.has_perm(permission):
            raise PermissionDenied


class AssetCreateView(PermissionRequiredMixin, CreateView):  # type: ignore[type-arg]
    permission_required = ("assets.view_asset", "assets.add_asset")
    scope = Scope.SITE
    form_class = AssetCreateForm
    template_name = "assets/create.html"

    def get_form_kwargs(self) -> dict[str, Any]:
        return super().get_form_kwargs() | {"user": self.request.user}

    def get_initial(self) -> dict[str, Any]:
        """`?parent=`: mở từ một tài sản để thêm tài sản con của nó."""
        given = self.request.GET.get("parent", "")
        if not (given.isascii() and given.isdigit() and len(given) < 19):
            return {}
        parent = visible_assets(self.request.user).filter(pk=given).first()
        return {"parent": parent} if parent else {}

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return super().get_context_data(back_url=reverse("core:list", args=["assets"]), **kwargs)

    def form_valid(self, form: Any) -> HttpResponse:
        try:
            asset = form.save()
        except ValidationError as error:
            form.add_error(None, error)
            return self.form_invalid(form)
        messages.success(self.request, f"Đã tạo tài sản “{asset.name}”.")
        return redirect("assets:detail", asset.pk)


class AssetDetailView(AssetView):
    def get(self, request: HttpRequest) -> HttpResponse:
        return self.show(self.make_form(self.asset), request.GET.get("tab", ""))

    def post(self, request: HttpRequest) -> HttpResponse:
        self.require("assets.change_asset")
        tab = request.POST.get("tab", "")
        problems: list[str] = []
        form: AssetForm | None = None
        try:
            with transaction.atomic():
                lock_asset_tree()
                current = reread_asset(self.asset, self.user)
                stale = request.POST.get("version") != current.updated_at.isoformat()
                data: QueryDict = request.POST
                clashes: list[str] = []
                if stale:
                    data, clashes = merge_stale(request.POST, self.make_form(current))
                form = self.make_form(current, data)
                valid = form.is_valid()
                if stale:
                    raise ValidationError(stale_message(STALE, form, clashes))
                if valid and form.has_changed():
                    form.save()
        except ValidationError as error:
            problems, valid = error.messages, False
        if valid:
            messages.success(request, "Đã lưu tài sản.")
            url = reverse("assets:detail", args=[self.asset.pk])
            return redirect(f"{url}?tab={tab}" if tab in TABS else url)
        return self.show(form, tab, problems)

    def make_form(self, asset: Asset, data: Any = None) -> Any:
        """None khi người xem không có quyền sửa."""
        if not self.user.has_perm("assets.change_asset"):
            return None
        form: Any = AssetForm(data, instance=asset, user=self.user)
        form.version = asset.updated_at.isoformat()
        return form

    def show(self, form: Any, tab: str, problems: list[str] | None = None) -> HttpResponse:
        # Đọc lại: form đã ghi đè các ô đang nhập vào bản nó giữ.
        asset = detail_queryset(self.user).filter(pk=self.asset.pk).first()
        if asset is None:
            raise Http404
        context = detail_context(asset, form, self.user, tab, problems or [])
        return render(self.request, "assets/detail.html", context)


class RelocateView(AssetView):
    """Nội dung hộp thoại Đổi vị trí. Xong thì trình duyệt mở lại trang tài sản."""

    permission = "assets.change_asset"

    def get(self, request: HttpRequest) -> HttpResponse:
        return self.show(RelocateForm(self.asset, self.user))

    def post(self, request: HttpRequest) -> HttpResponse:
        form = RelocateForm(self.asset, self.user, request.POST)
        if not form.is_valid():
            return self.show(form)
        try:
            move = relocate(self.asset, by=self.user, **form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
            return self.show(form)
        messages.success(request, f"Đã đổi vị trí {move.asset_count} tài sản.")
        url = reverse("assets:detail", args=[self.asset.pk])
        return HttpResponseClientRedirect(f"{url}?tab=history")

    def show(self, form: RelocateForm) -> HttpResponse:
        context = {
            "asset": self.asset,
            "form": form,
            "count": branch_size(self.asset),
            "relocate_url": reverse("assets:relocate", args=[self.asset.pk]),
        }
        return render(self.request, "assets/relocate.html", context)


class AssetDeleteView(AssetView):
    permission = "assets.delete_asset"

    def get(self, request: HttpRequest) -> HttpResponse:
        return self.show()

    def post(self, request: HttpRequest) -> HttpResponse:
        name = self.asset.name
        try:
            delete_asset(self.asset, by=self.user)
        except ValidationError as error:
            return self.show(" ".join(error.messages))
        messages.success(request, f"Đã xoá tài sản “{name}”.")
        return redirect("core:list", "assets")

    def show(self, error: str = "") -> HttpResponse:
        context = {
            "title": "Xoá tài sản",
            "noun": "tài sản",
            "object": self.asset,
            "back_url": reverse("assets:detail", args=[self.asset.pk]),
            "error": error,
        }
        return render(self.request, "core/crud/delete.html", context, status=409 if error else 200)
