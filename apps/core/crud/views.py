from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import ProtectedError
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase
from django.shortcuts import redirect
from django.urls import reverse
from django.views.generic import CreateView, DeleteView, ListView, TemplateView, UpdateView

from apps.core.scope import Scope

from .definition import CATALOG_ADMIN, CatalogDefinition, all_definitions, find
from .line_views import catalog_panel
from .listing import PAGE_SIZE, Row, column_label, make_cell, query_text, search


class CatalogIndexView(PermissionRequiredMixin, TemplateView):
    permission_required = CATALOG_ADMIN
    template_name = "core/crud/index.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        groups: dict[str, list[CatalogDefinition]] = {}
        for definition in all_definitions():
            if definition.opens_for(self.request.user):
                groups.setdefault(definition.group, []).append(definition)
        return super().get_context_data(groups=groups, **kwargs)


class CatalogMixin:
    """Tìm khai báo theo slug và kiểm quyền trên bảng của danh mục đó."""

    # Danh mục dùng chung cho cả nhà máy, không gắn tài sản.
    scope = Scope.GLOBAL
    action: str
    request: HttpRequest
    kwargs: dict[str, Any]
    definition: CatalogDefinition

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        definition = find(kwargs["slug"])
        if definition is None:
            raise Http404
        if not self.is_allowed(definition):
            raise PermissionDenied
        self.definition = definition
        response: HttpResponseBase = super().dispatch(request, *args, **kwargs)  # type: ignore[misc]
        return response

    def is_allowed(self, definition: CatalogDefinition) -> bool:
        return definition.allows(self.request.user, self.action)

    def get_queryset(self) -> Any:
        return self.definition.queryset()

    def get_object(self, queryset: Any = None) -> Any:
        # Bản của Django hiểu `slug` trong URL là một trường của model.
        item = self.get_queryset().filter(pk=self.kwargs["pk"]).first()
        if item is None:
            raise Http404
        return item

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        kwargs.setdefault("back_url", self.definition.list_url)
        context: dict[str, Any] = super().get_context_data(**kwargs)  # type: ignore[misc]
        return context


class CatalogListView(CatalogMixin, ListView):  # type: ignore[type-arg]
    template_name = "core/crud/list.html"
    paginate_by = PAGE_SIZE

    def is_allowed(self, definition: CatalogDefinition) -> bool:
        return definition.opens_for(self.request.user)

    def get_queryset(self) -> Any:
        return search(super().get_queryset(), self.definition.search, query_text(self.request))

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        definition = self.definition
        # Ai không vào được trang Danh mục thì không có nút quay lại trang đó.
        is_admin = self.request.user.has_perm(CATALOG_ADMIN)
        context = super().get_context_data(
            title=definition.title,
            noun=definition.noun,
            query=query_text(self.request),
            headers=[column_label(definition.model, name) for name in definition.columns],
            # Mã có thể trống, nên liên kết đặt ở cột tên.
            link_column=1 if definition.columns[0] == "code" else 0,
            back_url=reverse("core:catalog_index") if is_admin else None,
            **kwargs,
        )
        can_change = definition.allows(self.request.user, "change")
        context["rows"] = [
            Row(
                [make_cell(item, name) for name in definition.columns],
                reverse("core:catalog_update", args=[definition.slug, item.pk])
                if can_change
                else None,
            )
            for item in context["page_obj"]
        ]
        if definition.allows(self.request.user, "add"):
            context["create_url"] = reverse("core:catalog_create", args=[definition.slug])
            context["import_url"] = reverse("core:import", args=[definition.slug])
        return context


class CatalogFormMixin(CatalogMixin):
    template_name = "core/crud/form.html"
    form_invalid: Any

    def get_form_class(self) -> Any:
        return self.definition.build_form()

    def get_form_kwargs(self) -> dict[str, Any]:
        kwargs: dict[str, Any] = super().get_form_kwargs()  # type: ignore[misc]
        return kwargs | {"user": self.request.user}

    def form_valid(self, form: Any) -> HttpResponse:
        try:
            item = form.save()
        except ValidationError as invalid:
            form.add_error(None, invalid)
            invalid_page: HttpResponse = self.form_invalid(form)
            return invalid_page
        messages.success(self.request, f"Đã lưu {self.definition.noun} “{item}”.")
        return redirect(self.next_url(item))

    def next_url(self, item: Any) -> str:
        return self.definition.list_url


class CatalogCreateView(CatalogFormMixin, CreateView):  # type: ignore[type-arg,misc]
    action = "add"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return super().get_context_data(title=f"Thêm {self.definition.noun}", **kwargs)

    def next_url(self, item: Any) -> str:
        """Danh mục có dòng con thì mở trang sửa để nhập tiếp các dòng."""
        if not self.definition.sections:
            return self.definition.list_url
        return reverse("core:catalog_update", args=[self.definition.slug, item.pk])


class CatalogUpdateView(CatalogFormMixin, UpdateView):  # type: ignore[type-arg,misc]
    action = "change"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(title=f"Sửa {self.definition.noun}", **kwargs)
        if self.definition.allows(self.request.user, "delete"):
            args = [self.definition.slug, self.object.pk]
            context["delete_url"] = reverse("core:catalog_delete", args=args)
        context["panels"] = [
            catalog_panel(self.definition, self.object, section, self.request.user)
            for section in self.definition.sections
        ]
        return context


class CatalogDeleteView(CatalogMixin, DeleteView):  # type: ignore[type-arg]
    action = "delete"
    template_name = "core/crud/delete.html"

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        args = [self.definition.slug, self.object.pk]
        return super().get_context_data(
            title=f"Xoá {self.definition.noun}",
            noun=self.definition.noun,
            back_url=reverse("core:catalog_update", args=args),
            **kwargs,
        )

    def form_valid(self, form: Any) -> HttpResponse:
        name = str(self.object)
        try:
            self.definition.delete(self.object)
        except ProtectedError:
            error = "Đang được dùng ở nơi khác nên không xoá được."
        except ValidationError as invalid:
            error = " ".join(invalid.messages)
        else:
            messages.success(self.request, f"Đã xoá {self.definition.noun} “{name}”.")
            return redirect(self.definition.list_url)
        return self.render_to_response(self.get_context_data(form=form, error=error), status=409)
