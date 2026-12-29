"""Các danh sách của nhóm menu Tài sản. Cột và bộ lọc theo action 375–378, 943, 629 của site cũ."""

from __future__ import annotations

from typing import Any

from django.db.models import Q
from django.utils import timezone

from apps.core.lists.definition import Column, GroupBy, ListDefinition, Preset, register_list

from .costs import with_total_cost
from .filters import AssetFilterSet, AssetPartFilterSet, LocationHistoryFilterSet
from .models import Asset, AssetClass, AssetPart, LocationHistory

COLUMNS = (
    Column("name", "Tên", "name"),
    Column("code", "Mã", "code"),
    Column("extra_code", "Mã phụ", "extra_code"),
    Column("serial", "Serial", "serial"),
    Column("category", "Loại", "category__name"),
    Column("status", "Trạng thái", "status__name"),
    Column("importance", "Mức quan trọng", "importance__code"),
    Column("managing_department", "Bộ phận quản lý/sử dụng", "managing_department__name"),
    Column("location_code", "Vị trí chi tiết", "location_code__code"),
    Column("manufacturer", "Nhà sản xuất", "manufacturer__name"),
    Column("supplier", "Nhà cung cấp", "supplier__name"),
    Column("in_service_date", "Ngày bắt đầu sử dụng", "in_service_date", kind="date"),
    Column("maintenance_date", "Ngày bảo trì", kind="date"),
    Column("parent_name", "Tài sản cha"),
    Column("total_cost", "Tổng chi phí", kind="money", permission="workorders.view_workorder"),
)
GROUPS = (
    GroupBy("importance", "Mức quan trọng", "importance"),
    GroupBy("category", "Loại", "category"),
    GroupBy("origin", "Xuất xứ", "origin"),
    GroupBy("status", "Trạng thái", "status"),
    GroupBy("manufacturer", "Nhà sản xuất", "manufacturer"),
    GroupBy("supplier", "Nhà cung cấp", "supplier"),
    GroupBy("partner", "Đối tác", "partner"),
    GroupBy("department", "Bộ phận quản lý/sử dụng", "managing_department"),
    GroupBy("location_code", "Vị trí chi tiết", "location_code"),
    GroupBy("warranty_start", "Tháng bắt đầu bảo hành", "warranty_start", kind="month"),
    GroupBy("warranty_end", "Tháng hết hạn bảo hành", "warranty_end", kind="month"),
)
RELATED = (
    "category",
    "status",
    "importance",
    "managing_department",
    "location_code",
    "manufacturer",
    "supplier",
)


def in_warranty() -> Q:
    """Site cũ tính tài sản chưa tới ngày bắt đầu là hết hạn; ở đây nó không thuộc bên nào."""
    today = timezone.localdate()
    started = Q(warranty_start__isnull=True) | Q(warranty_start__lte=today)
    return started & Q(warranty_end__gte=today)


PRESETS = {
    "in-warranty": Preset("Còn hạn bảo hành", lambda user: in_warranty()),
    "out-of-warranty": Preset(
        "Hết hạn bảo hành", lambda user: Q(warranty_end__lt=timezone.localdate())
    ),
}
# (khoá, tiêu đề, tên gọi, lớp tài sản)
ASSET_LISTS: tuple[tuple[str, str, str, AssetClass | None], ...] = (
    ("assets", "Tất cả tài sản", "tài sản", None),
    ("asset-locations", "Cơ sở vật chất/Vị trí", "vị trí", AssetClass.LOCATION),
    ("asset-equipment", "Thiết bị", "thiết bị", AssetClass.EQUIPMENT),
    ("asset-tools", "Công cụ dụng cụ", "công cụ", AssetClass.TOOL),
)


def asset_list(key: str, title: str, noun: str, only: AssetClass | None) -> ListDefinition:
    columns: Any = COLUMNS
    if only == AssetClass.LOCATION:
        columns = tuple(column for column in COLUMNS if column.path != "managing_department")
    return ListDefinition(
        key=key,
        model=Asset,
        title=title,
        noun=noun,
        columns=columns,
        filterset=AssetFilterSet,
        search=("name", "code", "extra_code", "serial"),
        group_bys=GROUPS,
        presets=PRESETS,
        date_fields={
            "in_service_date": "Ngày bắt đầu sử dụng",
            "manufactured_date": "Ngày sản xuất",
            "warranty_end": "Hết hạn bảo hành",
        },
        annotate=with_total_cost,
        select_related=RELATED,
        default_sort="path",
        detail_url="assets:detail",
        row_template="assets/row.html",
        chart_group="category",
        chart_title=f"Số {noun} theo loại",
        create_url_name="assets:create",
        base=None if only is None else Q(asset_class=only),
        other_views={"Cây": "assets:tree"} if only is None else {},
    )


for _key, _title, _noun, _only in ASSET_LISTS:
    register_list(asset_list(_key, _title, _noun, _only))

register_list(
    ListDefinition(
        key="asset-parts",
        model=AssetPart,
        title="Phụ tùng trên thiết bị",
        noun="phụ tùng",
        columns=(
            Column("part", "Tên", "part__name"),
            Column("quantity", "SL", "quantity", "money"),
            Column("price", "Giá", "price", "money"),
            Column("uom", "ĐVT", "uom__name"),
            Column("installed_on", "Ngày lắp đặt", "installed_on", "date"),
            Column("asset", "Tài sản", "asset__full_name"),
        ),
        filterset=AssetPartFilterSet,
        search=("part__name", "part__code", "asset__name", "asset__code"),
        group_bys=(
            GroupBy("part", "Vật tư phụ tùng", "part"),
            GroupBy("asset", "Tài sản", "asset"),
        ),
        date_fields={"installed_on": "Ngày lắp đặt"},
        select_related=("part", "uom", "asset"),
        detail_url="assets:detail",
        detail_pk="asset_id",
        permission_model=Asset,
        row_template="assets/part_row.html",
    )
)

register_list(
    ListDefinition(
        key="asset-moves",
        model=LocationHistory,
        title="Lịch sử thay đổi vị trí",
        noun="lần đổi vị trí",
        columns=(
            Column("asset.name", "Tài sản", "asset__name"),
            Column("moved_at", "Ngày thay đổi vị trí", "moved_at", "datetime"),
            Column("source_label", "Vị trí nguồn"),
            Column("target_label", "Vị trí đích"),
            Column("from_code", "Mã vị trí cũ", "from_code__code"),
            Column("to_code", "Mã vị trí mới", "to_code__code"),
            Column("responsible", "Chịu trách nhiệm", "responsible__name"),
            Column("reason", "Lý do"),
        ),
        filterset=LocationHistoryFilterSet,
        search=("asset__name", "asset__code"),
        group_bys=(
            GroupBy("asset", "Tài sản", "asset"),
            GroupBy("month", "Tháng", "moved_at", kind="month"),
        ),
        date_fields={"moved_at": "Ngày thay đổi vị trí"},
        select_related=("asset", "from_code", "to_code", "responsible"),
        default_sort="-moved_at",
        detail_url="assets:detail",
        detail_pk="asset_id",
        permission_model=Asset,
        row_template="assets/move_row.html",
        chart_group="month",
        chart_title="Số lần đổi vị trí theo tháng",
    )
)
