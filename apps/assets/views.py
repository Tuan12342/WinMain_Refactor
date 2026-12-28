from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from apps.core.crud.listing import PAGE_SIZE, Cell, Row, query_text, search
from apps.core.scope import Scope

from .forms import SiteForm
from .mixins import ScopedDetailMixin
from .models import Site


class SiteListView(PermissionRequiredMixin, ListView):  # type: ignore[type-arg]
    # Vai trò tài sản có quyền xem Site, nhưng màn hình này thuộc Cấu hình, chỉ dành cho quản trị.
    permission_required = "assets.change_site"
    scope = Scope.SITE
    template_name = "core/crud/list.html"
    paginate_by = PAGE_SIZE

    def get_queryset(self) -> Any:
        sites = Site.objects.visible_to(self.request.user).select_related("root")
        sites = sites.annotate(user_count=Count("users", distinct=True)).order_by("name")
        return search(sites, ("name", "root__full_name"), query_text(self.request))

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(
            title="Site",
            noun="Site",
            query=query_text(self.request),
            headers=["Tên Site", "Tài sản gốc", "Số người dùng"],
            **kwargs,
        )
        context["rows"] = [
            Row(
                [Cell(site.name), Cell(site.root), Cell(site.user_count, "number")],
                reverse("assets:site_update", args=[site.pk]),
            )
            for site in context["page_obj"]
        ]
        if self.request.user.has_perm("assets.add_site"):
            context["create_url"] = reverse("assets:site_create")
        return context


class SiteFormMixin:
    model = Site
    form_class: Any = SiteForm
    template_name: Any = "assets/site_form.html"
    extra_context: Any = {"back_url": reverse_lazy("assets:site_list")}
    request: Any

    def get_form_kwargs(self) -> dict[str, Any]:
        kwargs: dict[str, Any] = super().get_form_kwargs()  # type: ignore[misc]
        return kwargs | {"user": self.request.user}

    def form_valid(self, form: Any) -> HttpResponse:
        site = form.save()
        messages.success(self.request, f"Đã lưu Site “{site}”.")
        return redirect("assets:site_list")


class SiteCreateView(
    PermissionRequiredMixin,
    SiteFormMixin,
    CreateView,  # type: ignore[type-arg]
):
    permission_required = "assets.add_site"
    scope = Scope.SITE


class SiteUpdateView(
    PermissionRequiredMixin,
    ScopedDetailMixin,
    SiteFormMixin,
    UpdateView,  # type: ignore[type-arg]
):
    permission_required = "assets.change_site"
