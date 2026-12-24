"""Phần chung của các form phiếu: ô chọn được phép, kiểm ngày, dự án và người nghiệm thu."""

from __future__ import annotations

from typing import Any

from django import forms
from django.db.models import Q, QuerySet

from apps.accounts.models import User
from apps.accounts.roles import VIEW_ALL_SITES
from apps.assets.fields import ScopedModelChoiceField, replace_visible
from apps.assets.models import Asset, Project, Site
from apps.assets.scoping import visible_assets
from apps.core.forms import AuditedModelForm, has_active
from apps.core.lists.lookups import LookupSelect

from .services import check_project

DATE_PAIRS = (
    ("planned_start", "planned_end", "Ngày kết thúc dự kiến phải sau ngày bắt đầu."),
    ("actual_start", "actual_end", "Ngày kết thúc thực tế phải sau ngày bắt đầu."),
    ("downtime_from", "downtime_to", "Ngày kết thúc dừng máy phải sau ngày bắt đầu."),
)


def check_date_pairs(form: Any, data: dict[str, Any]) -> None:
    for first, last, message in DATE_PAIRS:
        start, end = data.get(first), data.get(last)
        if start and end and end < start:
            form.add_error(last, message)


def approvers_for(user: User) -> QuerySet[User]:
    """Người cùng Site với `user` và người được xem mọi Site (người dùng chốt 2026-12-24)."""
    everywhere = User.objects.with_perm(VIEW_ALL_SITES)
    sites = Site.objects.visible_to(user).filter(root__isnull=False)
    members = Site.users.through.objects.filter(site__in=sites)
    return User.objects.filter(
        Q(pk__in=everywhere.values("pk")) | Q(pk__in=members.values("user")), is_active=True
    ).order_by("last_name", "first_name", "username")


class RelatedAssetsMixin:
    """Form có ô `related_assets`: chỉ hiện và chỉ thay những tài sản `user` thấy."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        related: Any = kwargs["instance"].related_assets.all()
        initial = {"related_assets": list(related.visible_to(kwargs["user"]))}
        kwargs["initial"] = initial | (kwargs.get("initial") or {})
        super().__init__(*args, **kwargs)

    def _save_m2m(self) -> None:
        form: Any = self
        related = form.cleaned_data.pop("related_assets", None)
        super()._save_m2m()  # type: ignore[misc]
        if related is not None:
            replace_visible(form.instance.related_assets, related, form.user)


class BaseWorkOrderForm(AuditedModelForm):
    """Quy tắc chung của phiếu nháp, nhập CSV và form sửa phiếu."""

    asset = ScopedModelChoiceField(
        Asset.objects.all(), label="Tài sản", widget=LookupSelect("assets")
    )
    project = ScopedModelChoiceField(
        Project.objects.all(), label="Dự án", required=False, widget=LookupSelect("projects")
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name == "approver":
                self.offer(name, approvers_for(self.user))
            elif isinstance(field, ScopedModelChoiceField):
                self.offer(name, field.queryset)
            elif type(field) is forms.ModelChoiceField and has_active(field.queryset):
                self.offer(name, field.queryset.filter(active=True))  # type: ignore[union-attr]

    def offer(self, name: str, allowed: Any) -> None:
        """Chỉ cho chọn trong `allowed`, cộng giá trị phiếu đang có.

        Giá trị đang có vốn đã hiện trên phiếu. Bỏ nó đi thì người sửa ô khác không lưu được, ví dụ
        dự án của Site cha hoặc danh mục đã ngừng dùng.
        """
        field: Any = self.fields[name]
        current = getattr(self.instance, f"{name}_id", None)
        if current is not None:
            model = allowed.model
            allowed = model._default_manager.filter(
                Q(pk__in=allowed.order_by().values("pk")) | Q(pk=current)
            ).order_by(*allowed.query.order_by)
        field.queryset = allowed

    def value_of(self, data: dict[str, Any], name: str) -> Any:
        """Giá trị sau khi lưu: ô không có trên form (đang bị khoá) thì lấy của phiếu."""
        return data[name] if name in data else getattr(self.instance, name, None)

    def asset_of(self, data: dict[str, Any]) -> Asset | None:
        """Tài sản sau khi lưu, dùng để kiểm dự án và người nghiệm thu."""
        return data.get("asset") or (self.instance.asset if self.instance.pk else None)

    def clean(self) -> dict[str, Any]:
        data = super().clean() or self.cleaned_data
        check_date_pairs(self, data)
        asset = self.asset_of(data)
        if asset is None:
            return data
        if {"asset", "project"} & set(self.changed_data):
            check_project(data.get("project"), asset)
        approver = data.get("approver")
        if (
            approver
            and {"asset", "approver"} & set(self.changed_data)
            and not visible_assets(approver).filter(pk=asset.pk).exists()
        ):
            self.add_error("approver", "Người này không thuộc Site của tài sản.")
        return data
