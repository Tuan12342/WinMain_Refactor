"""Báo cáo tuổi thọ thiết bị. Site cũ trả lỗi 500 khi có tài sản thiếu ngày."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.assets.durations import years_months
from apps.assets.models import Asset, AssetCategory, AssetClass
from apps.catalogs.models import Part, Partner
from apps.reports.rows import months_before
from apps.workorders.models import WorkOrderPart
from tests.factories import UserFactory, grant_role, make_asset, make_site, make_work_order

from .helpers import sheet_rows, table_of

pytestmark = pytest.mark.fr("FR-062")
URL = "/reports/lifetime/export/"


def years_ago(years: int, months: int = 0) -> date:
    return months_before(timezone.localdate(), years * 12 + months)


@pytest.fixture
def root(client: Client, roles: None) -> Asset:
    user = grant_role(UserFactory.create(), "maintenance_manager")
    place = AssetCategory.objects.get(depth=1, sys_code=AssetClass.LOCATION)
    top = make_asset("Xưởng", category=place)
    make_site("Site A", top, user)
    make_asset("Gian máy", top, category=place)
    make_asset(
        "Bơm 5 năm",
        top,
        code="B-05",
        serial="S1",
        origin="Nhật",
        supplier=Partner.objects.create(name="Ebara"),
        manufactured_date=years_ago(5),
        in_service_date=years_ago(3, 2),
    )
    make_asset("Quạt 5 năm 1 tháng", top, manufactured_date=years_ago(5, 1))
    make_asset("Máy 12 năm", top, manufactured_date=years_ago(12))
    make_asset("Thiếu ngày", top)
    client.force_login(user)
    found: Asset = Asset.objects.get(pk=top.pk)
    return found


def names(client: Client, root: Asset, **data: Any) -> set[str]:
    return {line[1] for line in lines_of(client, root, **data)}


def lines_of(client: Client, root: Asset, **data: Any) -> list[list[Any]]:
    return table_of(sheet_rows(client.get(URL, {"root": root.pk, **data})), "STT")[1]


def test_lifetime_report_with_missing_dates(client: Client, root: Asset) -> None:
    lines = {line[1]: line for line in lines_of(client, root)}
    # Có cả tài sản thiếu ngày, ô trống; vị trí không phải thiết bị nên không có.
    assert set(lines) == {"Bơm 5 năm", "Quạt 5 năm 1 tháng", "Máy 12 năm", "Thiếu ngày"}
    assert lines["Thiếu ngày"][8:10] == [None, None]
    assert client.get("/reports/lifetime/", {"root": root.pk}).status_code == 200


def test_age_range_leaves_undated_out_and_says_so(client: Client, root: Asset) -> None:
    assert names(client, root, years_from=5, years_to=5) == {"Bơm 5 năm"}
    assert names(client, root, years_from=6) == {"Máy 12 năm"}
    assert names(client, root, years_to=5) == {"Bơm 5 năm"}
    assert names(client, root, years_from=6, with_undated="on") == {"Máy 12 năm", "Thiếu ngày"}
    page = client.get("/reports/lifetime/", {"root": root.pk, "years_from": 6})
    assert page.context["left_out"].startswith("1 tài sản không tính được tuổi thọ")
    rows = sheet_rows(client.get(URL, {"root": root.pk, "years_from": 6}))
    assert any(str(row[0]).startswith("Ghi chú: 1 tài sản") for row in rows)


@pytest.mark.fr("SC-004")
def test_columns_and_heading_match_template(client: Client, root: Asset) -> None:
    pump = Asset.objects.get(code="B-05")
    WorkOrderPart.objects.create(
        work_order=make_work_order(pump),
        part=Part.objects.create(name="Phớt"),
        actual_quantity=2,
        price=150000,
    )
    rows = sheet_rows(client.get(URL, {"root": root.pk, "years_from": 1, "years_to": 9}))
    head, lines = table_of(rows, "STT")
    assert head == [
        "STT",
        "Tên thiết bị",
        "Mã",
        "Serial",
        "Xuất xứ",
        "Loại",
        "Chi phí",
        "Nguồn cung cấp",
        "Thời gian sử dụng",
        "Tuổi thọ",
        "Vị trí lắp đặt",
    ]
    assert lines[0] == [
        *(1, "Bơm 5 năm", "B-05", "S1", "Nhật", "Thiết bị", 300000, "Ebara"),
        *("3.02", "5.00", "Xưởng"),
    ]
    texts = [cell for row in rows for cell in row if isinstance(cell, str)]
    for expected in (
        "CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM",
        "Độc lập – Tự do – Hạnh phúc",
        "BÁO CÁO TUỔI THỌ THIẾT BỊ",
        f"Ngày báo cáo: {timezone.localdate():%d-%m-%Y}",
        "Khoa/phòng: Xưởng",
        "Tuổi thọ từ (năm): 1",
        "Tuổi thọ đến (năm): 9",
    ):
        assert expected in texts, expected


def test_zero_year_is_a_real_limit(client: Client, root: Asset) -> None:
    assert names(client, root, years_to=0) == set()
    rows = sheet_rows(client.get(URL, {"root": root.pk, "years_to": 0}))
    assert "Tuổi thọ đến (năm): 0" in [row[0] for row in rows]


@pytest.mark.fr("FR-001")
def test_foreign_branch_is_refused(client: Client, root: Asset, user: User) -> None:
    foreign = make_asset("Lò hơi")
    response = client.get("/reports/lifetime/", {"root": foreign.pk})
    assert "root" in response.context["form"].errors


@pytest.mark.parametrize("day", [date(2026, 3, 31), date(2026, 2, 28), date(2024, 2, 29)])
def test_months_before_agrees_with_shown_age(day: date) -> None:
    """Lọc bằng ngày phải cho đúng những dòng mà cột Tuổi thọ hiện ra."""
    for months in range(40):
        edge = months_before(day, months)
        text = years_months(edge, day)
        assert text is not None
        years, rest = text.split(".")
        assert int(years) * 12 + int(rest) == months
        following = date.fromordinal(edge.toordinal() + 1)
        assert years_months(following, day) != text
