from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from apps.accounts.models import Department, Employee
from apps.catalogs.models import Part, Partner
from apps.core.lists.filters import ListFilterSet, choice_filter, text_filter

from .models import (
    Asset,
    AssetCategory,
    AssetStatus,
    ImportanceLevel,
    LocationCode,
)


def children_of(parents: Any) -> list[int]:
    """Id các tài sản nằm ngay dưới những tài sản được chọn."""
    tree: Any = Asset.objects
    return [child.pk for parent in parents for child in tree.get_children(parent)]


class AssetFilterSet(ListFilterSet):
    name = text_filter("name", "Tên")
    code = text_filter("code", "Mã")
    extra_code = text_filter("extra_code", "Mã phụ")
    model_name = text_filter("model_name", "Model")
    category = choice_filter("category", "Loại", AssetCategory.objects.order_by("path"))
    status = choice_filter("status", "Trạng thái", AssetStatus.objects.all())
    importance = choice_filter("importance", "Mức quan trọng", ImportanceLevel.objects.all())
    parent = choice_filter(
        "pk", "Tài sản cha", Asset.objects.all(), lookup="assets", method="filter_parent"
    )
    location_code = choice_filter(
        "location_code", "Vị trí chi tiết", LocationCode.objects.all(), lookup="location-codes"
    )
    managing_department = choice_filter(
        "managing_department",
        "Bộ phận quản lý/sử dụng",
        Department.objects.all(),
        lookup="departments",
    )
    manufacturer = choice_filter(
        "manufacturer", "Nhà sản xuất", Partner.objects.all(), lookup="partners"
    )
    supplier = choice_filter("supplier", "Nhà cung cấp", Partner.objects.all(), lookup="partners")
    partner = choice_filter("partner", "Đối tác", Partner.objects.all(), lookup="partners")

    def filter_parent(self, items: QuerySet[Any], name: str, parents: Any) -> QuerySet[Any]:
        return items.filter(pk__in=children_of(parents)) if parents else items


class AssetPartFilterSet(ListFilterSet):
    asset = choice_filter("asset", "Tài sản", Asset.objects.all(), lookup="assets")
    part = choice_filter("part", "Vật tư", Part.objects.all(), lookup="parts")


class LocationHistoryFilterSet(ListFilterSet):
    asset = choice_filter("asset", "Tài sản", Asset.objects.all(), lookup="assets")
    responsible = choice_filter(
        "responsible", "Chịu trách nhiệm", Employee.objects.all(), lookup="employees"
    )
