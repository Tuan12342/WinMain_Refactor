"""Form quản trị người dùng: thông tin, vai trò, quyền lẻ, Site, mật khẩu."""

from __future__ import annotations

from typing import Any

from django import forms
from django.contrib.auth.forms import SetPasswordForm, SetPasswordMixin
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.assets.fields import ScopedModelMultipleChoiceField, replace_visible
from apps.assets.models import Site
from apps.core.forms import StyledFormMixin

from .models import User
from .roles import (
    ADMIN_ROLE,
    ASSET_ROLES,
    EXTRA_PERMISSIONS,
    GROUP_NAMES,
    MAINTENANCE_ROLES,
    ROLES,
    Role,
)

EXTRA_CODENAMES = [extra.codename for extra in EXTRA_PERMISSIONS]


def role_choices(roles: tuple[Role, ...]) -> list[tuple[str, str]]:
    return [("", "Không có"), *((role.key, role.label) for role in roles)]


class UserForm(StyledFormMixin, forms.ModelForm):  # type: ignore[type-arg]
    maintenance_role = forms.ChoiceField(
        label="Vai trò bảo trì", choices=role_choices(MAINTENANCE_ROLES), required=False
    )
    asset_role = forms.ChoiceField(
        label="Vai trò tài sản", choices=role_choices(ASSET_ROLES), required=False
    )
    is_administrator = forms.BooleanField(
        label="Quản trị hệ thống",
        required=False,
        help_text="Quản lý người dùng, Site, danh mục và thấy dữ liệu của mọi Site.",
    )
    extra_permissions = forms.MultipleChoiceField(
        label="Quyền lẻ",
        choices=[(extra.codename, extra.label) for extra in EXTRA_PERMISSIONS],
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    sites = ScopedModelMultipleChoiceField(
        Site.objects.all(),
        label="Site",
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="Người dùng chỉ thấy tài sản thuộc các Site này. Không chọn thì không thấy gì.",
    )

    class Meta:
        model = User
        fields = ("username", "last_name", "first_name", "email", "is_active")
        labels = {
            "username": "Tên đăng nhập",
            "last_name": "Họ và tên đệm",
            "first_name": "Tên",
            "email": "Email",
            "is_active": "Đang dùng",
        }
        help_texts = {
            "username": "Chỉ gồm chữ, số và các ký tự @ . + - _",
            "is_active": "Bỏ chọn thì người này không đăng nhập được nữa. Dữ liệu cũ vẫn giữ.",
        }

    def __init__(self, *args: Any, user: User, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.editor = user
        sites: Any = self.fields["sites"]
        sites.scope_to(user)
        if self.instance.pk:
            self._load_access()

    def _load_access(self) -> None:
        groups = set(self.instance.groups.values_list("name", flat=True))
        for name, roles in (("maintenance_role", MAINTENANCE_ROLES), ("asset_role", ASSET_ROLES)):
            # Có nhiều vai trò cùng nhóm thì vai trò cao nhất đã gồm các vai trò kia.
            held = (role.key for role in roles if role.group_name in groups)
            self.initial[name] = next(held, "")
        self.initial["is_administrator"] = ADMIN_ROLE.group_name in groups
        self.initial["extra_permissions"] = list(
            self._extras(self.instance.user_permissions.all()).values_list("codename", flat=True)
        )
        self.initial["sites"] = list(self.instance.sites.all())

    @staticmethod
    def _extras(permissions: Any) -> Any:
        return permissions.filter(content_type__app_label="accounts", codename__in=EXTRA_CODENAMES)

    def clean(self) -> dict[str, Any]:
        data = super().clean() or self.cleaned_data
        if self.instance.pk and self.instance.pk == self.editor.pk:
            if not data.get("is_active"):
                self.add_error("is_active", "Bạn không tự ngưng dùng tài khoản của mình được.")
            if not data.get("is_administrator") and not self.editor.is_superuser:
                self.add_error("is_administrator", "Bạn không tự bỏ quyền quản trị của mình được.")
        if Group.objects.filter(name__in=GROUP_NAMES).count() < len(GROUP_NAMES):
            # Thiếu nhóm mà vẫn lưu thì người dùng không nhận được quyền, cũng không ai biết.
            raise ValidationError("Chưa có đủ nhóm vai trò. Chạy lệnh sync_roles rồi thử lại.")
        return data

    @transaction.atomic
    def save(self, commit: bool = True) -> User:
        user: User = super().save()
        data = self.cleaned_data
        wanted = [ROLES[data[name]] for name in ("maintenance_role", "asset_role") if data[name]]
        if data["is_administrator"]:
            wanted.append(ADMIN_ROLE)
        # Chỉ thay phần do màn hình này quản lý; nhóm và quyền khác giữ nguyên.
        others = user.groups.exclude(name__in=GROUP_NAMES)
        groups = Group.objects.filter(name__in=[role.group_name for role in wanted])
        user.groups.set([*others, *groups])
        extras = self._extras(Permission.objects.all())
        kept = user.user_permissions.exclude(pk__in=extras)
        chosen = extras.filter(codename__in=data["extra_permissions"])
        user.user_permissions.set([*kept, *chosen])
        replace_visible(user.sites, data["sites"], self.editor)
        return user


class UserCreateForm(SetPasswordMixin, UserForm):  # type: ignore[type-arg]
    password1, password2 = SetPasswordMixin.create_password_fields(
        label1="Mật khẩu ban đầu", label2="Nhập lại mật khẩu"
    )

    field_order = ("username", "last_name", "first_name", "email", "password1", "password2")

    def clean(self) -> dict[str, Any]:
        self.validate_passwords()
        return super().clean()

    def _post_clean(self) -> None:
        # Tên, email chỉ có trong instance sau bước này; cần chúng để chặn mật khẩu giống tên.
        super()._post_clean()  # type: ignore[misc]
        self.validate_password_for_user(self.instance)

    def save(self, commit: bool = True) -> User:
        self.instance.set_password(self.cleaned_data["password1"])
        return super().save()


class PasswordResetForm(StyledFormMixin, SetPasswordForm):  # type: ignore[type-arg]
    """Quản trị đặt lại mật khẩu; người dùng phải đổi ở lần đăng nhập sau."""

    error_messages = {
        **SetPasswordForm.error_messages,
        "own_password": "Đổi mật khẩu của chính bạn ở menu tài khoản, mục Đổi mật khẩu.",
    }

    def __init__(self, *args: Any, editor: User, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.editor = editor

    def clean(self) -> dict[str, Any]:
        if self.editor.pk == self.user.pk:
            raise ValidationError(self.error_messages["own_password"], code="own_password")
        return super().clean() or self.cleaned_data

    def save(self, commit: bool = True) -> User:
        # Mật khẩu đổi thì mọi phiên đang mở của người đó tự hết hiệu lực.
        self.user.must_change_password = True
        user: User = super().save(commit)
        return user
