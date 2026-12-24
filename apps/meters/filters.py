from __future__ import annotations

from typing import Any

from django.db.models import QuerySet
from django_filters import ChoiceFilter

from apps.accounts.models import User
from apps.assets.models import Asset
from apps.catalogs.models import Uom
from apps.core.lists.filters import ListFilterSet, choice_filter, text_filter

from .models import Meter, MeterReading


class MeterFilterSet(ListFilterSet):
    name = text_filter("name", "Tên thông số")
    asset = choice_filter("asset", "Tài sản", Asset.objects.all(), lookup="assets")
    asset_path = text_filter("asset__full_name", "Đường dẫn đầy đủ")
    uom = choice_filter("uom", "ĐVT", Uom.objects.all())
    enabled = ChoiceFilter(
        field_name="enabled",
        label="Cho phép nhập",
        choices=[("True", "Đang dùng"), ("False", "Đã tắt")],
    )


def readers(user: Any) -> QuerySet[User]:
    """Người đã nhập các lần đọc `user` thấy; không lộ tài khoản khác."""
    entered = MeterReading.objects.visible_to(user).order_by().values("created_by")
    return User.objects.filter(pk__in=entered).order_by("last_name", "first_name", "username")


class MeterReadingFilterSet(ListFilterSet):
    meter = choice_filter(
        "meter", "Thông số", Meter.objects.select_related("asset"), lookup="meters"
    )
    asset = choice_filter("meter__asset", "Tài sản", Asset.objects.all(), lookup="assets")
    asset_path = text_filter("meter__asset__full_name", "Đường dẫn đầy đủ")
    uom = choice_filter("meter__uom", "ĐVT", Uom.objects.all())
    created_by = choice_filter("created_by", "Người nhập", User.objects.all())

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.filters["created_by"].field.queryset = readers(self.user)
