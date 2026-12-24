from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import load_workbook
from playwright.sync_api import Page, expect

from apps.catalogs.models import MaintenanceType
from apps.workorders.models import WorkOrder
from apps.workorders.statuses import Status
from tests.factories import make_work_order

from .conftest import assert_page_ok, choose
from .test_work_order_list_flow import signed_in, visible_link

__all__ = ["signed_in"]
pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]


@pytest.mark.fr("FR-060")
def test_preview_and_export_m4(signed_in: Page) -> None:
    page = signed_in
    page.goto("/reports/m4/")
    assert_page_ok(page, "report-form")
    page.get_by_label("Từ ngày").fill("2020-01-01")
    page.get_by_label("Đến ngày").fill("2019-01-01")
    page.get_by_role("button", name="Xem trước").click()
    expect(page.get_by_text("Đến ngày phải bằng hoặc sau từ ngày.")).to_be_visible()
    assert_page_ok(page, "report-errors")
    page.get_by_label("Đến ngày").fill("2100-01-01")
    choose(page, "asset", "xi mang", "Xưởng Xi măng")
    page.get_by_role("button", name="Xem trước").click()
    expect(page.get_by_text("Thay dầu hộp số")).to_be_visible()
    expect(page.get_by_text("1 phiếu chưa có ngày bắt đầu dự kiến")).to_be_visible()
    assert_page_ok(page, "report-preview")
    with page.expect_download() as download:
        page.get_by_role("button", name="Xuất Excel").click()
    sheet = load_workbook(BytesIO(Path(download.value.path()).read_bytes())).active
    assert sheet is not None
    assert "Thay dầu hộp số" in {row[1] for row in sheet.iter_rows(values_only=True)}


@pytest.mark.fr("FR-061")
def test_print_from_an_order(signed_in: Page) -> None:
    page = signed_in
    order = WorkOrder.objects.get(name="Thay dầu hộp số")
    kind = MaintenanceType.objects.get(code=3)
    make_work_order(order.asset, "Rò dầu", Status.OPEN, maintenance_type=kind)
    page.goto(f"/work-orders/{order.pk}/")
    page.get_by_role("button", name="In phiếu").click()
    link = page.get_by_role("link", name="Phiếu thực hiện bảo trì (PDF)")
    expect(link).to_be_visible()
    assert_page_ok(page, "order-print-menu")
    reply = page.request.get(str(link.get_attribute("href")))
    assert reply.body().startswith(b"%PDF")
    page.get_by_role("link", name="Phiếu bảo dưỡng định kỳ").click()
    page.get_by_label("Rò dầu").check()
    assert_page_ok(page, "order-m2")
    with page.expect_download() as download:
        page.get_by_role("button", name="Xuất Excel").click()
    assert download.value.suggested_filename.endswith(".xlsx")


@pytest.mark.fr("FR-073")
def test_pin_and_arrange_dashboard(signed_in: Page) -> None:
    page = signed_in
    visible_link(page, "Thay dầu hộp số")
    assert_page_ok(page, "home-default")
    page.goto("/lists/work-orders/?view=list&preset=unfinished")
    page.get_by_role("button", name="Bộ lọc đã lưu").click()
    page.get_by_label("Tên bộ lọc").or_(page.get_by_label("Lưu bộ lọc đang xem")).fill("Đang làm")
    page.get_by_label("Ghim ra Bảng làm việc", exact=True).select_option(label="Biểu đồ")
    assert_page_ok(page, "saved-filter-menu")
    page.get_by_role("button", name="Lưu bộ lọc").click()
    expect(page.get_by_text("Đã ghim “Đang làm” ra Bảng làm việc.")).to_be_visible()

    page.goto("/")
    expect(page.locator(".tile-chart canvas")).to_be_visible()
    page.get_by_role("link", name="Sắp xếp ô").click()
    page.get_by_role("button", name="Đưa Đang làm lên").click()
    page.get_by_role("button", name="Đưa Đang làm lên").click()
    expect(page.locator(".tile h2").first).to_have_text("Đang làm")
    page.get_by_label("Cách hiện Quá hạn").select_option(label="Số đếm")
    page.locator(".tile", has_text="Quá hạn").get_by_role("button", name="Đổi cách hiện").click()
    expect(page.locator(".tile-count")).to_contain_text("1 phiếu")
    expect(page.locator(".tile-chart canvas")).to_be_visible()
    assert_page_ok(page, "home-edit")
    page.locator(".tile", has_text="Việc của tôi").get_by_role("button", name="Bỏ ghim").click()
    expect(page.get_by_role("heading", name="Việc của tôi")).to_have_count(0)
    page.get_by_role("link", name="Xong").click()
    assert_page_ok(page, "home-tiles")
