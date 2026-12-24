"""In một phiếu: M1 (PDF), M2 (Excel)."""

from __future__ import annotations

import pytest
from django.test import Client
from django.utils import timezone

from apps.assets.models import Asset
from apps.catalogs.models import MaintenanceType, Part, Task, Uom, WorkOrderStatus
from apps.core.models import ExportLog
from apps.reports.pdf import StaticOnlyFetcher
from apps.workorders.models import WorkOrder, WorkOrderPart, WorkOrderTask
from apps.workorders.statuses import Status
from tests.factories import make_asset, make_work_order
from tests.workorders.conftest import Plant, noon

from .helpers import font_names, pdf_text, sheet_rows, table_of

HIDDEN = {2, 3, 4, 7, 8, 15}


@pytest.fixture
def order(client: Client, plant: Plant) -> WorkOrder:
    client.force_login(plant.manager)
    found = plant.orders[0]
    found.name = "Kiểm tra cơ cấu Ưỡng của Quỹ đạo"
    found.overview = "Nghiệm thu sau sửa chữa"
    found.description = "Khoá điện trước khi mở nắp"
    found.save()
    WorkOrderTask.objects.create(
        work_order=found,
        task=Task.objects.create(name="Bôi trơn ổ đỡ"),
        description="Dùng mỡ chịu nhiệt",
        estimate_hours=2,
        actual_hours="2.5",
        assignee=plant.employee,
    )
    WorkOrderPart.objects.filter(work_order=found).update(uom=Uom.objects.create(name="Cái"))
    return found


def corrective(asset: Asset, name: str, status: int = Status.OPEN) -> WorkOrder:
    kind = MaintenanceType.objects.get(code=3)
    return make_work_order(asset, name, status, maintenance_type=kind, planned_start=noon())


@pytest.mark.fr("SC-004")
def test_m1_contains_all_fields(client: Client, order: WorkOrder) -> None:
    response = client.get(f"/reports/work-orders/{order.pk}/m1/")
    assert response["Content-Type"] == "application/pdf"
    text = pdf_text(response)
    start, end = (
        timezone.localtime(day) for day in (order.planned_start, order.planned_end) if day
    )
    assert (end - start).days == 2
    for expected in (
        "PHIẾU THỰC HIỆN BẢO TRÌ",
        "Ký hiệu: M1",
        "Lần ban hành: 01",
        "Ngày ban hành:",
        "Tổng số trang in: 1",
        f"Tên công việc: {order.name}",
        f"Mã công việc: {order.code}",
        "Người thực hiện: Nguyễn Văn Thợ",
        "Ngày hoàn thành: ....",
        "Tài sản: Máy nghiền",
        "Thời gian thực hiện (h): ....",
        "Vị trí lắp đặt: Xưởng Clinker",
        "Thời gian dự kiến (h): 48",
        f"Ngày thực hiện (dự kiến): {end:%d-%m-%Y %H:%M}",
        "Mô tả chung Nghiệm thu sau sửa chữa",
        "Chi tiết Khoá điện trước khi mở nắp",
        "Nội dung thực hiện",
        "Chi tiết công việc",
        "Kết quả (Y/N)",
        "Bôi trơn ổ đỡ",
        "Dùng mỡ chịu nhiệt",
        "Vật tư",
        "SL dự kiến",
        "SL thực tế",
        "ĐVT",
        "Vòng bi",
        "Cái",
        "Đã xong",
        "Chưa xong",
        "Ghi chú:",
        "Ngày.........tháng.........năm",
        "Trưởng BP. Bảo trì",
        "Đơn vị quản lý thiết bị",
        "Đơn vị thực hiện bảo trì",
        "(Ký, họ tên)",
        "Ngày in:",
        "Trang 1/1",
    ):
        assert expected in text, expected
    # Mọi chữ đều dùng font chép kèm, không rơi về font của máy chủ.
    fonts = font_names(response)
    assert fonts
    assert all("Print-Sans" in name for name in fonts), fonts
    assert ExportLog.objects.get().detail == order.code


def test_m1_escapes_text_from_users(client: Client, order: WorkOrder) -> None:
    order.overview = '<img src="file:///etc/passwd"> <b>đậm</b>'
    order.save()
    assert "<b>đậm</b>" in pdf_text(client.get(f"/reports/work-orders/{order.pk}/m1/"))


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/x.png",
        "http://127.0.0.1:8000/",
        "file:///etc/passwd",
        "file:///static/../config/settings/base.py",
        "file:///static/%2e%2e/.env",
        "file://host/static/css/fonts.css",
        "ftp://example.com/x",
    ],
)
def test_print_reads_only_static_files(url: str) -> None:
    with pytest.raises((ValueError, FileNotFoundError)):
        StaticOnlyFetcher().fetch(url)


@pytest.mark.parametrize("path", ["m1/", "m2/", "m2/export/"])
def test_printing_is_hidden_and_refused_by_status(
    client: Client, order: WorkOrder, path: str
) -> None:
    detail = f"/work-orders/{order.pk}/"
    for status in WorkOrderStatus.objects.all():
        WorkOrder.objects.filter(pk=order.pk).update(status=status)
        allowed = status.code not in HIDDEN
        response = client.get(f"/reports/work-orders/{order.pk}/{path}")
        assert response.status_code == (200 if allowed else 302), status
        if not allowed:
            assert response["Location"] == detail
        assert ("In phiếu" in client.get(detail).content.decode()) is allowed, status


@pytest.mark.fr("FR-001")
@pytest.mark.parametrize("path", ["m1/", "m2/", "m2/export/"])
def test_foreign_order_cannot_be_printed(client: Client, plant: Plant, path: str) -> None:
    foreign = WorkOrder.objects.get(name="Của Site khác")
    client.force_login(plant.manager)
    assert client.get(f"/reports/work-orders/{plant.orders[0].pk}/{path}").status_code == 200
    assert client.get(f"/reports/work-orders/{foreign.pk}/{path}").status_code == 404


@pytest.mark.fr("FR-061")
def test_m2_candidates_exclude_closed(client: Client, plant: Plant, order: WorkOrder) -> None:
    waiting = corrective(plant.machine, "Rò dầu")
    for status in (Status.DONE, Status.CANCELLED):
        corrective(plant.machine, "Đã khép", status)
    corrective(make_asset("Quạt", Asset.objects.get(code="XC")), "Máy khác")
    page = client.get(f"/reports/work-orders/{order.pk}/m2/")
    assert list(page.context["form"].fields["orders"].queryset) == [waiting]
    closed = WorkOrder.objects.filter(name="Đã khép").values_list("pk", flat=True)
    refused = client.get(f"/reports/work-orders/{order.pk}/m2/export/", {"orders": list(closed)})
    assert refused["Content-Type"].startswith("text/html")
    assert "Có phiếu vừa đóng" in refused.content.decode()


@pytest.mark.fr("SC-004")
def test_m2_matches_template(client: Client, plant: Plant, order: WorkOrder) -> None:
    extra = corrective(plant.machine, "Rò dầu")
    WorkOrderPart.objects.create(
        work_order=extra, part=Part.objects.create(name="Gioăng"), quantity=4
    )
    skipped = corrective(plant.machine, "Không chọn")
    rows = sheet_rows(
        client.get(f"/reports/work-orders/{order.pk}/m2/export/", {"orders": [extra.pk]})
    )
    texts = [cell for row in rows for cell in row if isinstance(cell, str)]
    for expected in (
        "PHIẾU BẢO DƯỠNG ĐỊNH KỲ",
        "Ký hiệu: M2",
        "Lần ban hành: 01",
        "Ngày ban hành:",
        f"Tên công việc: {order.name}",
        f"Mã công việc: {order.code}",
        "Tài sản: Máy nghiền",
        "Vị trí lắp đặt: Xưởng Clinker",
        "Người giải quyết: Nguyễn Văn Thợ",
        f"Ngày bắt đầu dự kiến: {noon(-3):%d-%m-%Y %H:%M}",
        "Ngày bắt đầu thực tế: ",
        "Ngày kết thúc thực tế: ",
        "Trưởng BP. Bảo trì",
        "Đơn vị quản lý thiết bị",
        "Đơn vị thực hiện bảo trì",
        "(Ký, họ tên)",
    ):
        assert expected in texts, expected
    assert any(text.startswith("Ghi chú: ...") for text in texts)
    head, lines = table_of(rows, "Công việc định kỳ (WO định kỳ)")
    assert head == [
        "Công việc định kỳ (WO định kỳ)",
        "Nội dung công việc",
        "Thời gian dự kiến (h)",
        "Thời gian thực tế (h)",
        "Người giải quyết",
        "Kết quả",
    ]
    assert lines == [["Bôi trơn ổ đỡ", "Dùng mỡ chịu nhiệt", 2, 2.5, "Nguyễn Văn Thợ", None]]
    head, lines = table_of(rows, "Công việc đột xuất")
    assert head == [
        "Công việc đột xuất",
        "Nội dung công việc",
        "Mã c. việc",
        "Ngày bđ dự kiến",
        "Người giải quyết",
        "Kết quả",
    ]
    assert [line[2] for line in lines] == [extra.code]
    head, lines = table_of(rows, "Vật tư")
    assert head == ["Vật tư", "WO Code", "SL dự kiến", "SL thực tế", "Đơn vị"]
    # Vật tư gộp của cả phiếu định kỳ và phiếu đột xuất đã chọn.
    assert [line[:3] for line in lines] == [
        ["Vòng bi", order.code, 2],
        ["Gioăng", extra.code, 4],
    ]
    assert skipped.code not in str(rows)
    assert ExportLog.objects.get().detail == f"{order.code}, {extra.code}"
