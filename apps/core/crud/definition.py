"""Khai báo một danh mục để có đủ danh sách, thêm, sửa, xoá mà không phải viết view riêng."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

from django.db.models import Model, QuerySet
from django.forms import CheckboxSelectMultiple, Widget, modelform_factory
from django.urls import reverse

from apps.core.forms import AuditedModelForm
from apps.core.lines.section import LineSection

CATALOG_ADMIN = "accounts.change_user"
"""Quản trị hệ thống: mở được trang Danh mục và cả danh mục không ai sửa được."""


def delete_object(item: Any) -> None:
    item.delete()


@dataclass(frozen=True)
class CatalogDefinition:
    slug: str
    model: type[Model]
    group: str
    columns: tuple[str, ...] = ("code", "name", "description", "active")
    fields: tuple[str, ...] = ("code", "name", "description", "active")
    """Trường nhập được. Để trống thì danh mục chỉ xem."""
    form_class: type[AuditedModelForm] = AuditedModelForm
    search: tuple[str, ...] = ("code", "name")
    select_related: tuple[str, ...] = ()
    delete: Callable[[Any], None] = delete_object
    """Ném ValidationError kèm lý do nếu không cho xoá."""
    sections: tuple[LineSection, ...] = ()
    """Bảng dòng con sửa ngay trên trang sửa danh mục."""

    @property
    def noun(self) -> str:
        return str(self.model._meta.verbose_name)

    @property
    def title(self) -> str:
        return self.noun[0].upper() + self.noun[1:]

    @property
    def list_url(self) -> str:
        return reverse("core:catalog_list", args=[self.slug])

    def permission(self, action: str) -> str:
        return f"{self.model._meta.app_label}.{action}_{self.model._meta.model_name}"

    def allows(self, user: Any, action: str) -> bool:
        if action != "view" and not self.fields:
            return False
        return bool(user.has_perm(self.permission(action)))

    def opens_for(self, user: Any) -> bool:
        """Mở được màn hình danh mục. Chỉ có quyền xem thì chưa đủ: quyền đó dành cho ô chọn."""
        # Quyền lẻ như `task_create` cho thêm, sửa mà không kèm quyền xem.
        if self.allows(user, "add") or self.allows(user, "change"):
            return True
        return self.allows(user, "view") and bool(user.has_perm(CATALOG_ADMIN))

    def queryset(self) -> QuerySet[Any]:
        items = self.model._default_manager.all()
        return items.select_related(*self.select_related) if self.select_related else items

    def build_form(self) -> type[AuditedModelForm]:
        checkbox_lists: dict[str, type[Widget] | Widget] = {
            field.name: CheckboxSelectMultiple
            for field in self.model._meta.many_to_many
            if field.name in self.fields
        }
        form: Any = modelform_factory(
            self.model, form=self.form_class, fields=self.fields, widgets=checkbox_lists
        )
        return cast("type[AuditedModelForm]", form)


_registry: dict[str, CatalogDefinition] = {}


def register(*definitions: CatalogDefinition) -> None:
    for definition in definitions:
        if definition.slug in _registry:
            raise ValueError(f"Danh mục {definition.slug} khai báo hai lần")
        if hasattr(definition.queryset(), "visible_to"):
            raise ValueError(f"{definition.slug} có phạm vi Site, phải viết view riêng có lọc")
        _registry[definition.slug] = definition


def find(slug: str) -> CatalogDefinition | None:
    return _registry.get(slug)


def all_definitions() -> tuple[CatalogDefinition, ...]:
    return tuple(_registry.values())
