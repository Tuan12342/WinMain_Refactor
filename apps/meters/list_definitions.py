from __future__ import annotations

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from apps.core.chatter.registry import register_chatter
from apps.core.imports.spec import ImportSpec, register_import
from apps.core.lists.dates import day_start
from apps.core.lists.definition import Column, GroupBy, ListDefinition, Preset, register_list
from apps.core.lists.lookups import Lookup, register_lookup
from apps.core.lists.timeline import Timeline
from apps.planning.limits import meter_limits

from .filters import MeterFilterSet, MeterReadingFilterSet
from .forms import MeterForm, ReadingImportForm, lock_imported
from .labels import meter_labels, meter_series
from .models import Meter, MeterReading


def read_today() -> Q:
    today = timezone.localdate()
    return Q(read_at__gte=day_start(today), read_at__lt=day_start(today + timedelta(days=1)))


register_list(
    ListDefinition(
        key="meters",
        model=Meter,
        title="Thông số",
        noun="thông số",
        columns=(
            Column("name", "Tên thông số", "name"),
            Column("asset.name", "Tài sản", "asset__name"),
            Column("enabled_label", "Cho phép nhập", "enabled"),
            Column("uom", "ĐVT", "uom__name"),
            Column("last_read_at", "Ngày đọc cuối", "last_read_at", "datetime"),
            Column("last_value", "Giá trị cuối", "last_value", "number"),
            Column("previous_read_at", "Ngày đọc trước", "previous_read_at", "datetime"),
            Column("previous_value", "Giá trị trước", "previous_value", "number"),
            Column("difference", "Chênh lệch", "difference", "number"),
        ),
        filterset=MeterFilterSet,
        search=("name", "asset__name", "asset__code"),
        group_bys=(
            GroupBy("asset_name", "Tài sản", "asset__name"),
            GroupBy("asset", "Tài sản (có đường dẫn)", "asset"),
            GroupBy("name", "Tên thông số", "name"),
            GroupBy("last_read", "Ngày đọc cuối", "last_read_at", kind="day"),
        ),
        date_fields={"last_read_at": "Ngày đọc cuối"},
        select_related=("asset", "uom"),
        default_sort="name",
        detail_url="meters:detail",
        create_url_name="meters:create",
        row_template="meters/row.html",
    )
)

register_list(
    ListDefinition(
        key="meter-readings",
        model=MeterReading,
        title="Lịch sử thông số",
        noun="lần đọc",
        columns=(
            Column("meter.name", "Tên thông số", "meter__name"),
            Column("meter.asset.name", "Tài sản", "meter__asset__name"),
            Column("read_at", "Ngày đọc", "read_at", "datetime"),
            Column("value", "Giá trị", "value", "number"),
            Column("difference", "Chênh lệch", "difference", "number"),
            Column("meter.uom", "ĐVT", "meter__uom__name"),
            Column("created_by", "Người nhập", "created_by__last_name"),
            Column("notes", "Ghi chú", "notes"),
        ),
        filterset=MeterReadingFilterSet,
        search=("meter__name", "meter__asset__name", "meter__asset__code"),
        group_bys=(
            GroupBy("meter", "Tên thông số", "meter", labels=meter_labels),
            GroupBy("day", "Ngày", "read_at", kind="day"),
            GroupBy("user", "Người nhập", "created_by"),
        ),
        presets={"today": Preset("Trong ngày", lambda user: read_today())},
        date_fields={"read_at": "Ngày đọc"},
        select_related=("meter__asset", "meter__uom", "created_by"),
        default_sort="-read_at",
        detail_url="meters:reading",
        row_template="meters/reading_row.html",
        timeline=Timeline(
            "meter",
            "read_at",
            (("value", "Giá trị"), ("difference", "Chênh lệch")),
            meter_series,
            meter_limits,
        ),
    )
)

register_lookup(
    Lookup(
        "meters",
        "meters.view_meter",
        lambda user: (
            Meter.objects.visible_to(user)
            .select_related("asset")
            .order_by("name", "asset__name", "pk")
        ),
        ("name", "asset__name", "asset__code"),
    )
)

register_chatter(Meter)

register_import(
    ImportSpec(
        key="meters",
        title="thông số",
        permission="meters.add_meter",
        form_class=MeterForm,
        back_url_name="core:list",
        back_url_key="meters",
        note="Ở cột Tài sản, ghi mã hoặc tên đầy đủ (Cha / Con).",
    )
)
register_import(
    ImportSpec(
        key="meter-readings",
        title="lần đọc",
        permission="meters.add_meterreading",
        form_class=ReadingImportForm,
        back_url_name="core:list",
        back_url_key="meter-readings",
        prepare=lock_imported,
        note="Ở cột Tài sản, ghi mã hoặc tên đầy đủ (Cha / Con). Các dòng được ghi lần lượt từ "
        "trên xuống: dòng cuối của mỗi thông số thành giá trị cuối, dù ngày đọc sớm hơn.",
    )
)
