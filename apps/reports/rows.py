"""Lấy dòng cho từng báo cáo, luôn qua `visible_to`."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.assets.costs import with_total_cost
from apps.assets.models import Asset, AssetCategory, AssetClass
from apps.core.lists.dates import day_start
from apps.workorders.models import WorkOrder

Data = dict[str, Any]


def _matching_orders(user: Any, data: Data) -> QuerySet[Any]:
    """Mọi điều kiện trừ ngày."""
    items: QuerySet[Any] = WorkOrder.objects.visible_to(user)
    if data["status"]:
        items = items.filter(status__in=data["status"])
    if data["asset"]:
        items = items.filter(asset__path__startswith=data["asset"].path)
    if data["assignee"]:
        items = items.filter(assignee=data["assignee"])
    if data["maintenance_type"]:
        items = items.filter(maintenance_type__in=data["maintenance_type"])
    return items


def orders_by(date_field: str) -> Callable[[Any, Data], QuerySet[Any]]:
    def rows(user: Any, data: Data) -> QuerySet[Any]:
        items: Any = _matching_orders(user, data).filter(
            **{
                f"{date_field}__gte": day_start(data["date_from"]),
                f"{date_field}__lt": day_start(data["date_to"] + timedelta(days=1)),
            }
        )
        found: QuerySet[Any] = (
            items.with_costs()
            .select_related(
                "status", "asset", "maintenance_type", "priority", "assignee", "approver"
            )
            .order_by(date_field, "code")
        )
        return found

    return rows


def orders_without(date_field: str, label: str) -> Callable[[Any, Data], str]:
    def note(user: Any, data: Data) -> str:
        count = _matching_orders(user, data).filter(**{f"{date_field}__isnull": True}).count()
        return f"{count} phiếu chưa có {label} nên không nằm trong báo cáo." if count else ""

    return note


def _branch(user: Any, data: Data) -> QuerySet[Any]:
    assets: Any = Asset.objects.all()
    items: QuerySet[Any] = (
        assets.visible_to(user)
        .filter(path__startswith=data["root"].path)
        .exclude(pk=data["root"].pk)
        .exclude(asset_class=AssetClass.LOCATION)
    )
    if data["category"]:
        chosen = AssetCategory.objects.filter(path__startswith=data["category"].path)
        items = items.filter(category__in=chosen)
    return items


def _undated() -> Q:
    """Không tính được tuổi thọ: thiếu ngày sản xuất, hoặc ngày nằm ở tương lai."""
    today = timezone.localdate()
    return Q(manufactured_date__isnull=True) | Q(manufactured_date__gt=today)


def _filters_age(data: Data) -> bool:
    return data["years_from"] is not None or data["years_to"] is not None


def lifetime_rows(user: Any, data: Data) -> QuerySet[Any]:
    items = _branch(user, data)
    if _filters_age(data):
        today = timezone.localdate()
        in_range = ~_undated()
        if data["years_from"] is not None:
            in_range &= Q(manufactured_date__lte=months_before(today, data["years_from"] * 12))
        if data["years_to"] is not None:
            # "Đến 5 năm" lấy cả máy 5 năm lẻ vài ngày; đủ 5 năm 1 tháng thì đã quá.
            in_range &= Q(manufactured_date__gt=months_before(today, data["years_to"] * 12 + 1))
        items = items.filter(in_range | _undated() if data["with_undated"] else in_range)
    return with_total_cost(items.select_related("category", "supplier")).order_by("path")


def lifetime_left_out(user: Any, data: Data) -> str:
    if data["with_undated"] or not _filters_age(data):
        return ""
    count = _branch(user, data).filter(_undated()).count()
    if not count:
        return ""
    return (
        f"{count} tài sản không tính được tuổi thọ vì chưa có ngày sản xuất hợp lệ "
        "nên không nằm trong báo cáo."
    )


def months_before(day: date, months: int) -> date:
    """Lùi đúng số tháng; tháng đích ngắn hơn thì lấy ngày cuối tháng."""
    total = day.year * 12 + day.month - 1 - months
    year, month = divmod(total, 12)
    following = date(year + month // 11, (month + 1) % 12 + 1, 1)
    return date(year, month + 1, min(day.day, (following - timedelta(days=1)).day))
