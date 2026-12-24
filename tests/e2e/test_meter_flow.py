from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from io import StringIO

import pytest
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.utils import timezone
from playwright.sync_api import Page, expect

from apps.accounts.models import User
from apps.meters.models import Meter, MeterReading
from apps.meters.services import record_reading, refresh_last
from tests.factories import UserFactory, grant_role, make_asset, make_meter, make_site

from .conftest import assert_page_ok, choose, network_down
from .test_repair_request_flow import enter

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]


@pytest.fixture
def meters(page: Page) -> list[Meter]:
    call_command("sync_roles", stdout=StringIO())
    keeper = grant_role(UserFactory.create(username="thongso"), "asset_staff")
    keeper.user_permissions.add(Permission.objects.get(codename="meter_entry"))
    root = make_asset("Xưởng Xi măng")
    make_site("Xi măng", root, keeper)
    machine = make_asset("Máy nghiền", root, code="MN-01")
    kinds = (("Độ rung ổ trục trước", "mm/s"), ("Độ rung ổ trục sau", "mm/s"), ("Giờ chạy", "Giờ"))
    created = [make_meter(machine, name, uom) for name, uom in kinds]
    user = User.objects.get(pk=keeper.pk)
    for index, meter in enumerate(created):
        for day in range(6):
            record_reading(
                meter,
                value=Decimal(index * 100 + day * 3 + day % 2 * 5),
                read_at=timezone.now() - timedelta(days=10 - day),
                notes="",
                by=user,
            )
    return created


def test_quick_update_then_fix(page: Page, meters: list[Meter]) -> None:
    enter(page, "thongso")
    if page.viewport_size and page.viewport_size["width"] < 992:
        page.get_by_role("button", name="Mở menu").click()
    page.get_by_role("link", name="Thông số", exact=True).click()
    page.locator("a:visible", has_text="Giờ chạy").first.wait_for()
    assert_page_ok(page, "meter-list")
    page.locator("a:visible", has_text="Giờ chạy").first.click()
    expect(page.locator("[data-timeline][data-ready] canvas").first).to_be_visible()
    expect(page.locator(".reading-early")).to_be_empty()

    page.get_by_label("Ngày đọc").fill("2026-01-02T08:00")
    page.get_by_label("Giá trị").focus()
    expect(page.locator(".reading-early")).to_contain_text("Sớm hơn lần đọc trước")
    page.get_by_role("button", name="Cập nhật").click()
    expect(page.locator(".has-error")).to_have_count(1)
    assert_page_ok(page, "meter-detail-error")

    page.get_by_label("Giá trị").fill("1234.5")
    page.get_by_label("Ghi chú").fill("Đọc bù")
    page.get_by_role("button", name="Cập nhật").click()
    expect(page.locator(".app-toast", has_text="Đã ghi 1,234.5 Giờ.")).to_be_visible()
    expect(page.locator(".meter-value")).to_have_text("1,234.5")
    expect(page.locator("[data-timeline][data-ready] canvas").first).to_be_visible()
    assert_page_ok(page, "meter-detail")

    page.get_by_role("button", name="Chênh lệch").click()
    expect(page.get_by_role("button", name="Chênh lệch")).to_have_attribute("aria-pressed", "true")
    page.get_by_role("link", name="Sửa lần đọc 1,234.5").click()
    assert_page_ok(page, "meter-reading-edit")
    page.get_by_label("Giá trị").fill("234.5")
    page.get_by_role("button", name="Lưu").click()
    expect(page.locator(".meter-value")).to_have_text("234.5")
    page.get_by_role("link", name="Xoá lần đọc 234.5").click()
    page.get_by_role("button", name="Xoá lần đọc").click()
    expect(page.locator(".meter-value")).to_have_text("220")
    assert meters[2].readings.count() == 6


def test_enter_all_meters_of_an_asset(page: Page, meters: list[Meter]) -> None:
    enter(page, "thongso")
    page.goto(f"/assets/{meters[0].asset_id}/?tab=events")
    expect(page.get_by_role("link", name="Giờ chạy")).to_be_visible()
    assert_page_ok(page, "asset-meters")
    page.get_by_role("link", name="Nhập giá trị").click()
    page.get_by_role("button", name="Lưu các giá trị").click()
    expect(page.get_by_role("alert").first).to_contain_text("ít nhất một thông số")
    assert_page_ok(page, "meter-entry-error")
    page.get_by_label("Giá trị Độ rung ổ trục trước").fill("4.25")
    page.get_by_label("Giá trị Giờ chạy").fill("300")
    page.get_by_role("button", name="Lưu các giá trị").click()
    expect(page.locator(".app-toast", has_text="Đã ghi 2 lần đọc.")).to_be_visible()
    expect(page.get_by_text("Lần trước 4.25 mm/s")).to_be_visible()
    assert_page_ok(page, "meter-entry")


def test_compare_meters_and_save_filter(page: Page, meters: list[Meter]) -> None:
    MeterReading.objects.create(
        meter=meters[2], read_at=timezone.now() - timedelta(days=90), value=1, difference=0
    )
    enter(page, "thongso")
    page.goto("/lists/meter-readings/?view=chart")
    ready = page.locator("[data-timeline][data-ready] canvas").first
    expect(ready).to_be_visible()
    assert_page_ok(page, "meter-chart")
    # Hai đơn vị là hai khung: cùng một ngày phải nằm thẳng cột dù số liệu dài ngắn khác nhau.
    places = page.evaluate(
        """() => {
            const chart = echarts.getInstanceByDom(document.querySelector("[data-canvas]"));
            const day = Date.now() - 8 * 86400000;
            return [0, 1].map((xAxisIndex) => chart.convertToPixel({ xAxisIndex }, day));
        }"""
    )
    assert abs(places[0] - places[1]) < 1
    page.get_by_text("Bộ lọc và nhóm").click()
    for name in ("trước", "sau"):
        choose(page, "meter", f"ổ trục {name}", f"Độ rung ổ trục {name}")
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Áp dụng").click()
    expect(ready).to_be_visible()
    page.get_by_role("button", name="Bộ lọc đã lưu").click()
    page.get_by_label("Lưu bộ lọc đang xem").fill("Cụm nghiền")
    page.get_by_role("button", name="Lưu bộ lọc", exact=True).click()
    page.goto("/lists/meter-readings/?view=list")
    page.locator("a:visible", has_text="Giờ chạy").first.wait_for()
    assert_page_ok(page, "meter-readings")
    page.get_by_role("button", name="Bộ lọc đã lưu").click()
    page.get_by_role("link", name="Cụm nghiền", exact=True).click()
    expect(ready).to_be_visible()
    expect(page.locator(".list-footer").first).to_contain_text("trong 12")


def test_chart_failure_can_be_retried(page: Page, meters: list[Meter]) -> None:
    enter(page, "thongso")
    with network_down(page, "**/timeline/**"):
        page.goto(f"/meters/{meters[0].pk}/")
        expect(page.get_by_text("Không tải được biểu đồ")).to_be_visible()
        assert_page_ok(page, "meter-chart-failed")
    page.get_by_role("button", name="Thử lại").click()
    expect(page.locator("[data-timeline][data-ready] canvas").first).to_be_visible()


@pytest.mark.fr("FR-051")
def test_2400_points_drawn_under_one_second(page: Page, meters: list[Meter]) -> None:
    """Tính từ lúc trang bắt đầu xin dữ liệu tới lúc vẽ xong."""
    meter = meters[2]
    MeterReading.objects.bulk_create(
        MeterReading(
            meter=meter,
            read_at=timezone.now() - timedelta(hours=8 * n),
            value=5000 - n + n % 9,
            difference=1,
        )
        for n in range(2400)
    )
    refresh_last(meter)
    enter(page, "thongso")
    page.goto(f"/lists/meter-readings/?view=chart&meter={meter.pk}")
    expect(page.locator("[data-timeline][data-ready] canvas").first).to_be_visible()
    # Vẽ lại từ đầu trong trang đã nạp sẵn, để không tính thời gian đăng nhập và nạp thư viện.
    spent = page.evaluate(
        """async () => {
            const root = document.querySelector("[data-timeline]");
            const copy = root.cloneNode(true);
            delete copy.dataset.ready;
            copy.querySelector("[data-canvas]").replaceChildren();
            copy.querySelector("[data-canvas]").removeAttribute("_echarts_instance_");
            root.replaceWith(copy);
            const started = performance.now();
            start(copy);
            while (!copy.dataset.ready) await new Promise(requestAnimationFrame);
            return performance.now() - started;
        }"""
    )
    print(f"2.400 điểm: {spent:.0f} ms")
    assert spent < 1000
    assert_page_ok(page, "meter-chart-2400")
