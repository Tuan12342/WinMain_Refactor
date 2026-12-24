"""M3, M4, M5. Tiêu đề cột chép tay từ mẫu gốc, độc lập với definitions.py."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from time import perf_counter
from typing import Any

import pytest
from django.test import Client

from apps.assets.models import Asset
from apps.catalogs.models import WorkOrderStatus
from apps.core.models import ExportLog
from apps.workorders.models import WorkOrder
from apps.workorders.statuses import Status
from tests.factories import UserFactory, grant_role, make_asset, make_work_order
from tests.workorders.conftest import Plant, noon

from .helpers import period, sheet_rows, table_of

pytestmark = pytest.mark.fr("FR-060")

M3 = [
    "Mã CV",
    "Tên Công Việc",
    "Nội Dung Công Việc",
    "Tài Sản",
    "Vị Trí Lắp Đặt",
    "Trạng Thái",
    "Ngày Tới Hạn",
    "Loại Công Việc",
    "Số Giờ Ước Tính",
    "Người Thực Hiện",
    "Chi Phí Ước Tính",
    "Chi Phí Thực Tế",
]
M4 = [
    "Mã CV",
    "Tên Công Việc",
    "Nội Dung Công Việc",
    "Ghi chú hoàn thành công việc",
    "Tài Sản",
    "Vị Trí Lắp Đặt",
    "Trạng Thái",
    "Loại Công Việc",
    "Độ Ưu Tiên",
    "Tiến Độ (%)",
    "Ngày BĐ Dự Kiến",
    "Ngày KT Dự Kiến",
    "Ngày BĐ Thực Tế",
    "Ngày KT Thực Tế",
    "Người Giải Quyết",
    "Người Phê Duyệt",
    "Chi Phí Ước Tính",
    "Chi Phí Thực Tế",
]
M5 = [*M3[:10], "Người Phê Duyệt", *M3[10:]]


def statuses(*codes: int) -> list[int]:
    return list(WorkOrderStatus.objects.filter(code__in=codes).values_list("pk", flat=True))


def export(client: Client, key: str, **data: Any) -> list[list[Any]]:
    return sheet_rows(client.get(f"/reports/{key}/export/", period(**data)))


@pytest.fixture
def viewer(client: Client, plant: Plant) -> Plant:
    done = plant.orders[3]
    done.actual_start, done.actual_end = noon(-40), noon(-38)
    done.save()
    client.force_login(plant.manager)
    return plant


@pytest.mark.fr("SC-004")
@pytest.mark.parametrize(
    ("key", "columns", "codes", "title", "issue"),
    [
        ("m3", M3, [Status.OPEN], "DANH SÁCH CÔNG VIỆC CHƯA HOÀN THÀNH", "1"),
        ("m4", M4, [], "DANH SÁCH CÔNG VIỆC", "01"),
        ("m5", M5, [Status.DONE], "DANH SÁCH CÔNG VIỆC ĐÃ HOÀN THÀNH", "01"),
    ],
)
def test_report_columns_match_template(
    client: Client,
    viewer: Plant,
    key: str,
    columns: list[str],
    codes: list[int],
    title: str,
    issue: str,
) -> None:
    rows = export(client, key, status=statuses(*codes))
    texts = [cell for row in rows for cell in row if isinstance(cell, str)]
    for expected in (
        title,
        f"Ký hiệu: {key.upper()}",
        f"Lần ban hành: {issue}",
        "Ngày ban hành:",
        f"Từ ngày: {noon(-500):%d-%m-%Y}",
        f"Đến ngày: {noon(500):%d-%m-%Y}",
        "Tổng:",
    ):
        assert expected in texts
    head, lines = table_of(rows, "Mã CV")
    assert head == columns
    assert lines
    if key == "m4":
        assert {"Duyệt", "Đơn vị sử dụng", "Đơn vị bảo trì", "Người lập"} <= set(texts)
        assert "Ngày ...... tháng ...... năm ........." in texts


def test_values_come_from_the_order(client: Client, viewer: Plant) -> None:
    order = viewer.orders[0]
    order.overview, order.completion_notes = "=1+1", "Đã siết lại"
    order.save()
    head, lines = table_of(export(client, "m4"), "Mã CV")
    row = dict(zip(head, next(line for line in lines if line[0] == order.code), strict=True))
    # Chữ bắt đầu bằng `=` vẫn là chữ.
    assert row["Nội Dung Công Việc"] == "=1+1"
    assert row["Ghi chú hoàn thành công việc"] == "Đã siết lại"
    assert (row["Tài Sản"], row["Vị Trí Lắp Đặt"]) == ("Máy nghiền", "Xưởng Clinker")
    assert row["Người Giải Quyết"] == "Nguyễn Văn Thợ"
    assert row["Người Phê Duyệt"] == "quanly"
    start = row["Ngày BĐ Dự Kiến"]
    assert isinstance(start, datetime)
    assert start.date() == noon(-3).date()
    head, lines = table_of(export(client, "m3", status=statuses(Status.OPEN)), "Mã CV")
    row = dict(zip(head, next(line for line in lines if line[0] == order.code), strict=True))
    assert row["Số Giờ Ước Tính"] == 48


def test_totals_equal_sum_of_rows(client: Client, viewer: Plant) -> None:
    rows = export(client, "m4")
    head, lines = table_of(rows, "Mã CV")
    total = next(row for row in rows if row[0] == "Tổng:")
    for label, expected in (("Chi Phí Ước Tính", 700000), ("Chi Phí Thực Tế", 750000)):
        index = head.index(label)
        assert total[index] == sum(line[index] for line in lines) == expected
    page = client.get("/reports/m4/", period())
    assert '<td class="number">700,000</td>' in page.content.decode()


def test_status_choices_follow_the_template(client: Client, viewer: Plant) -> None:
    for key, wrong in (("m3", Status.DONE), ("m3", Status.CANCELLED), ("m5", Status.OPEN)):
        response = client.get(f"/reports/{key}/", period(status=statuses(wrong)))
        assert "status" in response.context["form"].errors, (key, wrong)
    for key, required in (("m3", True), ("m5", True), ("m4", False)):
        form = client.get(f"/reports/{key}/", period()).context["form"]
        assert ("status" in form.errors) is required, key


def test_dates_used_by_each_report(client: Client, viewer: Plant) -> None:
    """M3, M4 lọc theo bắt đầu dự kiến; M5 theo kết thúc thực tế. Tính cả ngày đầu và ngày cuối."""
    done = viewer.orders[3]
    planned, ended = noon(-40).date(), noon(-38).date()

    def codes(key: str, day: date, **data: Any) -> list[str]:
        days = {"date_from": day.isoformat(), "date_to": day.isoformat()}
        rows = sheet_rows(client.get(f"/reports/{key}/export/", days | data))
        return [line[0] for line in table_of(rows, "Mã CV")[1]]

    done_only = statuses(Status.DONE)
    assert codes("m4", planned) == [done.code]
    assert codes("m5", ended, status=done_only) == [done.code]
    assert codes("m5", planned, status=done_only) == []


def test_asset_filter_includes_whole_branch(client: Client, viewer: Plant) -> None:
    root = Asset.objects.get(code="XC")
    part = make_asset("Vòng bi máy nghiền", Asset.objects.get(pk=viewer.machine.pk))
    deep = make_work_order(part, "Ở nhánh con", planned_start=noon())
    everything = {line[0] for line in table_of(export(client, "m4", asset=root.pk), "Mã CV")[1]}
    assert deep.code in everything
    below = {line[0] for line in table_of(export(client, "m4", asset=part.pk), "Mã CV")[1]}
    assert below == {deep.code}


def test_orders_without_date_are_counted(client: Client, viewer: Plant) -> None:
    message = "1 phiếu chưa có ngày bắt đầu dự kiến nên không nằm trong báo cáo."
    assert client.get("/reports/m4/", period()).context["left_out"] == message
    assert f"Ghi chú: {message}" in [row[0] for row in export(client, "m4")]


@pytest.mark.fr("FR-001")
def test_report_respects_site(client: Client, viewer: Plant) -> None:
    foreign = WorkOrder.objects.get(name="Của Site khác")
    assert foreign.code not in {line[0] for line in table_of(export(client, "m4"), "Mã CV")[1]}
    response = client.get("/reports/m4/", period(asset=viewer.foreign.pk))
    assert "asset" in response.context["form"].errors
    assert "Lò hơi" not in response.content.decode()
    refused = client.get("/reports/m4/export/", period(asset=viewer.foreign.pk))
    assert refused.status_code == 302


def test_wrong_input_returns_to_the_form(client: Client, viewer: Plant) -> None:
    response = client.get("/reports/m4/export/", period(first=5, last=1), follow=True)
    assert "Đến ngày phải bằng hoặc sau từ ngày." in response.content.decode()
    assert not ExportLog.objects.exists()
    assert client.get("/reports/khong-co/").status_code == 404


def test_only_maintenance_roles_open_reports(client: Client, roles: None) -> None:
    for role, status in (("guest", 200), ("asset_manager", 403), ("admin", 403)):
        client.force_login(grant_role(UserFactory.create(), role))
        for path in ("", "export/"):
            response = client.get(f"/reports/m4/{path}", period())
            assert response.status_code == status, (role, path)
        assert ("/reports/m4/" in client.get("/").content.decode()) is (status == 200)


def test_every_export_is_logged(client: Client, viewer: Plant) -> None:
    export(client, "m4", asset=viewer.machine.pk)
    log = ExportLog.objects.get()
    assert (log.user, log.title, log.row_count) == (viewer.manager, "Danh sách công việc", 3)
    assert "Tài sản: Xưởng Clinker / Máy nghiền" in log.detail
    client.get("/lists/work-orders/export/?preset=overdue")
    assert ExportLog.objects.filter(title="Phiếu công việc", row_count=1).exists()
    # Quản lý bảo trì không xem được nhật ký này; quản trị thì có.
    assert client.get("/lists/export-logs/").status_code == 403
    client.force_login(grant_role(UserFactory.create(), "admin"))
    assert "Danh sách công việc" in client.get("/lists/export-logs/").content.decode()


def test_m4_with_3000_orders_is_fast(client: Client, viewer: Plant) -> None:
    status = WorkOrderStatus.objects.get(code=Status.DONE)
    first = noon(-30)
    WorkOrder.objects.bulk_create(
        WorkOrder(
            code=f"T{number:05}",
            name="Thay dầu",
            asset=viewer.machine,
            status=status,
            planned_start=first + timedelta(minutes=number),
        )
        for number in range(3000)
    )
    started = perf_counter()
    _, lines = table_of(export(client, "m4", status=[status.pk]), "Mã CV")
    assert perf_counter() - started < 10
    assert len(lines) == 3001
