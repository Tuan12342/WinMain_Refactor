"""Các phần của trang tài sản được tải hoặc lưu riêng bằng HTMX."""

from __future__ import annotations

import mimetypes
from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import FileResponse, Http404, HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import get_object_or_404, render

from apps.core.chatter.services import record_changes, snapshot
from apps.core.lines.section import LinePanel
from apps.core.lines.views import LineActions, LineListActions, LineOwnerView
from apps.core.models import Attachment
from apps.meters.panels import asset_meters_context

from .action_forms import BomForm, EmployeesForm, ImageForm
from .asset_views import AssetView
from .boms import add_parts_from_boms
from .detail_context import LAZY_TABS, gallery_context
from .history import history_context
from .images import remove_image, set_image
from .lines import SECTIONS, make_panel, may
from .models import Asset, AssetImage
from .services import lock_asset, lock_asset_tree


class AssetTabView(AssetView):
    """Nội dung một tab, tải khi người dùng mở nó."""

    def get(self, request: HttpRequest, tab: str) -> HttpResponse:
        if tab not in LAZY_TABS:
            raise Http404
        context: dict[str, Any] = getattr(self, f"{tab}_context")()
        template = "assets/parts.html" if tab == "parts" else f"assets/tab_{tab}.html"
        return render(request, template, context)

    def parts_context(self) -> dict[str, Any]:
        return parts_context(self.asset, self.user)

    def events_context(self) -> dict[str, Any]:
        panel = make_panel(self.asset, "events", self.user)
        return {"panel": panel} | asset_meters_context(self.asset, self.user)

    def employees_context(self) -> dict[str, Any]:
        return employees_context(self.asset, self.user)

    def documents_context(self) -> dict[str, Any]:
        files = Attachment.objects.for_object(self.asset).select_related("uploaded_by")
        return {"attachments": files}

    def history_context(self) -> dict[str, Any]:
        return history_context(self.asset, self.user)


def parts_context(asset: Asset, user: Any, **options: Any) -> dict[str, Any]:
    can_change = may(user, "parts", "change")
    form = options.pop("bom_form", None) or (BomForm(asset) if can_change else None)
    result = options.pop("result", "")
    return {
        "asset": asset,
        "panel": make_panel(asset, "parts", user, **options),
        "bom_form": form,
        "result": result,
    }


def render_parts(request: HttpRequest, asset: Asset, user: Any, **options: Any) -> HttpResponse:
    context = parts_context(asset, user, **options) | {"swapped": True}
    return render(request, "assets/parts.html", context)


def employees_context(
    asset: Asset, user: Any, form: Any = None, result: str = ""
) -> dict[str, Any]:
    can_change = may(user, "employees", "change")
    return {
        "asset": asset,
        "people": asset.employees.select_related("department", "manager"),
        "form": form or (EmployeesForm(asset) if can_change else None),
        "result": result,
    }


class AssetLineOwnerView(LineOwnerView, AssetView):
    """Nối khung dòng con với một tài sản."""

    sections = SECTIONS

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        action = "delete" if request.POST.get("action") == "delete" else "change"
        if request.method == "POST" and not may(request.user, kwargs["section"], action):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    @property
    def owner(self) -> Asset:
        return self.asset

    @owner.setter
    def owner(self, asset: Asset) -> None:
        self.asset = asset

    def make_panel(self, key: str, **options: Any) -> LinePanel:
        return make_panel(self.owner, key, self.user, **options)

    def lock(self, key: str) -> None:
        if key == "events":
            # Sự kiện có thể sinh phiếu, mà lập phiếu thì phải khoá cây trước khi khoá tài sản.
            lock_asset_tree()
        self.owner = lock_or_404(self.asset, self.user)

    def show(self, key: str, **options: Any) -> HttpResponse:
        if key != "parts":
            return super().show(key, **options)
        return render_parts(self.request, self.owner, self.user, **options)


class AssetLineListView(LineListActions, AssetLineOwnerView):
    pass


class AssetLineView(LineActions, AssetLineOwnerView):
    pass


def lock_or_404(asset: Asset, user: Any) -> Asset:
    try:
        return lock_asset(asset.pk, user)
    except Asset.DoesNotExist as error:
        raise Http404 from error


class AssetBomView(AssetView):
    """Lưu các BOM đã chọn rồi thêm vật tư còn thiếu từ chúng."""

    permission = "assets.change_asset"
    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        form = BomForm(self.asset, request.POST)
        if not form.is_valid():
            return self.show(bom_form=form)
        with transaction.atomic():
            asset = lock_or_404(self.asset, self.user)
            before = snapshot(asset, ["boms"])
            asset.boms.set(form.cleaned_data["boms"])
            record_changes(asset, before, snapshot(asset, ["boms"]), self.user)
            added = add_parts_from_boms(asset, by=self.user)
        return self.show(result=f"Đã thêm {added} vật tư." if added else "Không có vật tư nào mới.")

    def show(self, **options: Any) -> HttpResponse:
        return render_parts(self.request, self.asset, self.user, **options)


class AssetEmployeesView(AssetView):
    permission = "assets.change_asset"
    http_method_names = ["post"]

    def post(self, request: HttpRequest) -> HttpResponse:
        form = EmployeesForm(self.asset, request.POST)
        if not form.is_valid():
            return self.show(form)
        with transaction.atomic():
            asset = lock_or_404(self.asset, self.user)
            before = snapshot(asset, ["employees"])
            asset.employees.set(form.cleaned_data["employees"])
            record_changes(asset, before, snapshot(asset, ["employees"]), self.user)
        return self.show(None, "Đã lưu danh sách người dùng.")

    def show(self, form: Any, result: str = "") -> HttpResponse:
        context = employees_context(self.asset, self.user, form, result) | {"swapped": True}
        return render(self.request, "assets/tab_employees.html", context)


class AssetImageView(AssetView):
    """GET: ảnh, `?size=thumb` là ảnh nhỏ. POST: tải ảnh lên ô này, `action=delete` thì bỏ ảnh."""

    def get(self, request: HttpRequest, slot: int) -> FileResponse:
        images = AssetImage.objects.visible_to(self.user)
        image = get_object_or_404(images, asset=self.asset, slot=slot)
        file = image.thumbnail if request.GET.get("size") == "thumb" else image.file
        # Ảnh đã được vẽ lại lúc tải lên nên hiện thẳng trong trang được.
        kind = mimetypes.guess_type(str(file.name))[0] or "application/octet-stream"
        try:
            response = FileResponse(file.open("rb"), content_type=kind)
        except FileNotFoundError as error:
            raise Http404 from error
        response["Cache-Control"] = "private, max-age=0"
        return response

    def post(self, request: HttpRequest, slot: int) -> HttpResponse:
        self.require("assets.change_asset")
        if slot not in AssetImage.SLOTS:
            raise Http404
        problem = ""
        try:
            if request.POST.get("action") == "delete":
                remove_image(self.asset, slot, by=self.user)
            else:
                form = ImageForm(slot, request.POST, request.FILES)
                if form.is_valid():
                    set_image(self.asset, slot, form.cleaned_data["file"], by=self.user)
                else:
                    problem = " ".join(map(str, form.errors["file"]))
        except ValidationError as error:
            problem = " ".join(error.messages)
        except Asset.DoesNotExist as error:
            raise Http404 from error
        context = gallery_context(self.asset, self.user, {slot: problem}) | {"focus": slot}
        return render(request, "assets/gallery.html", context)
