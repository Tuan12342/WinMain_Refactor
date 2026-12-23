from __future__ import annotations

from typing import Any

from django.contrib import messages
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from apps.core.crud.listing import PAGE_SIZE, Cell, Row, query_text, search
from apps.core.scope import Scope

from .models import User
from .roles import GROUP_NAMES
from .user_forms import PasswordResetForm, UserCreateForm, UserForm


class UserAdminMixin(PermissionRequiredMixin):
    """Người dùng là dữ liệu chung, chỉ Quản trị vào được."""

    scope = Scope.GLOBAL
    permission_required: Any = "accounts.change_user"
    extra_context: Any = {"back_url": reverse_lazy("accounts:user_list")}
    request: Any

    def get_queryset(self) -> Any:
        users = User.objects.order_by("last_name", "first_name", "username")
        if not self.request.user.is_superuser:
            # Đặt lại được mật khẩu của superuser là chiếm được quyền superuser.
            users = users.filter(is_superuser=False)
        return users


class UserListView(UserAdminMixin, ListView):  # type: ignore[type-arg]
    permission_required = "accounts.view_user"
    template_name = "core/crud/list.html"
    paginate_by = PAGE_SIZE
    extra_context = None

    def get_queryset(self) -> Any:
        users = super().get_queryset().prefetch_related("groups", "sites")
        fields = ("username", "last_name", "first_name", "email")
        # Gõ cả họ tên: mỗi từ phải khớp ít nhất một ô.
        for word in query_text(self.request).split():
            users = search(users, fields, word)
        return users

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(
            title="Người dùng",
            noun="người dùng",
            query=query_text(self.request),
            headers=["Tên", "Tên đăng nhập", "Vai trò", "Site", "Lần truy cập cuối", "Đang dùng"],
            **kwargs,
        )
        context["rows"] = [self.make_row(user) for user in context["page_obj"]]
        if self.request.user.has_perm("accounts.add_user"):
            context["create_url"] = reverse("accounts:user_create")
        return context

    def make_row(self, user: User) -> Row:
        roles = sorted(
            (group.name for group in user.groups.all() if group.name in GROUP_NAMES),
            key=GROUP_NAMES.index,
        )
        cells = [
            Cell(user.get_full_name() or user.username),
            Cell(user.username),
            Cell(", ".join(roles)),
            Cell(", ".join(site.name for site in user.sites.all())),
            Cell(user.last_login, "datetime"),
            Cell(user.is_active, "flag"),
        ]
        can_change = self.request.user.has_perm("accounts.change_user")
        return Row(cells, reverse("accounts:user_update", args=[user.pk]) if can_change else None)


class UserFormMixin(UserAdminMixin):
    template_name: Any = "accounts/user_form.html"

    def get_form_kwargs(self) -> dict[str, Any]:
        kwargs: dict[str, Any] = super().get_form_kwargs()  # type: ignore[misc]
        return kwargs | {"user": self.request.user}

    def form_valid(self, form: Any) -> HttpResponse:
        user = form.save()
        messages.success(self.request, f"Đã lưu người dùng “{user}”.")
        return redirect("accounts:user_list")


class UserCreateView(UserFormMixin, CreateView):  # type: ignore[type-arg]
    permission_required = "accounts.add_user"
    form_class = UserCreateForm


class UserUpdateView(UserFormMixin, UpdateView):  # type: ignore[type-arg]
    form_class = UserForm
    # Mặc định Django đặt tên biến là `user`, đè mất người đang đăng nhập trong base.html.
    context_object_name = "account"


class UserPasswordView(UserAdminMixin, UpdateView):  # type: ignore[type-arg]
    form_class: Any = PasswordResetForm
    template_name = "accounts/user_password.html"
    context_object_name = "account"

    def get_form_kwargs(self) -> dict[str, Any]:
        kwargs = super().get_form_kwargs()
        kwargs["user"] = kwargs.pop("instance")
        return kwargs | {"editor": self.request.user}

    def form_valid(self, form: Any) -> HttpResponse:
        user = form.save()
        messages.success(self.request, f"Đã đặt lại mật khẩu của “{user}”.")
        return redirect("accounts:user_update", pk=user.pk)
