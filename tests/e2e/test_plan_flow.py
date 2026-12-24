from __future__ import annotations

from datetime import timedelta
from io import StringIO

import pytest
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.utils import timezone
from playwright.sync_api import Page, expect

from apps.catalogs.models import EventType
from apps.meters.services import record_reading
from apps.planning.models import GenerationLog, MaintenancePlan, MeterRule, TimeRule
from apps.workorders.models import WorkOrder
from tests.factories import (
    UserFactory,
    grant_role,
    grant_workflow,
    make_asset,
    make_meter,
    make_site,
)

from .conftest import assert_page_ok, choose
from .test_repair_request_flow import enter

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]


@pytest.fixture
def plan(page: Page) -> MaintenancePlan:
    call_command("sync_roles", stdout=StringIO())
    boss = grant_workflow(grant_role(UserFactory.create(username="kehoach"), "maintenance_manager"))
    names = ["plan_create", "plan_approve", "meter_entry"]
    boss.user_permissions.add(*Permission.objects.filter(codename__in=names))
    root = make_asset("Xưởng Xi măng")
    make_site("Xi măng", root, boss)
    machine = make_asset("Máy nghiền", root, code="MN-01")
    meter = make_meter(machine, "Độ rung", "mm/s")
    boss = type(boss).objects.get(pk=boss.pk)
    for day in range(4):
        moment = timezone.now() - timedelta(days=5 - day)
        record_reading(meter, value=2 + day, read_at=moment, notes="", by=boss)  # type: ignore[arg-type]
    EventType.objects.create(name="Va đập")
    return MaintenancePlan.objects.create(
        name="Bảo dưỡng máy nghiền", code="KH-01", asset=machine, completion_days=2, created_by=boss
    )


@pytest.mark.fr("FR-040")
def test_create_rule_approve_and_generate(page: Page, plan: MaintenancePlan) -> None:
    enter(page, "kehoach")
    assert_page_ok(page, "home-scheduler-silent")
    expect(page.get_by_text("Bộ định thời đã ngừng.")).to_be_visible()
    page.goto("/maintenance-plans/new/")
    page.get_by_role("button", name="Tạo kế hoạch").click()
    expect(page.locator(".has-error")).to_have_count(2)
    assert_page_ok(page, "plan-create-error")
    page.get_by_label("Tên", exact=False).first.fill("Đại tu máy nghiền")
    choose(page, "asset", "nghiền", "Máy nghiền")
    page.get_by_role("button", name="Tạo kế hoạch").click()
    expect(page.get_by_text("Chưa có luật nào.")).to_have_count(3)
    assert_page_ok(page, "plan-no-rules")

    page.get_by_role("link", name="Thêm luật thời gian").click()
    page.locator("#id_name").fill("Kiểm tra tuần")
    page.locator("#id_frequency").fill("1")
    assert_page_ok(page, "rule-time")
    page.get_by_role("button", name="Thêm luật", exact=True).click()
    expect(page.get_by_role("link", name="Kiểm tra tuần", exact=True)).to_be_visible()
    assert_page_ok(page, "plan-rules")

    page.get_by_role("button", name="Xem trước và duyệt").click()
    expect(page.get_by_text("Duyệt bây giờ sẽ sinh ngay")).to_be_visible()
    assert_page_ok(page, "plan-approve")
    page.get_by_role("button", name="Duyệt và sinh 1 phiếu").click()
    expect(page.locator(".app-toast", has_text="Đã sinh 1 phiếu")).to_be_visible()
    order = WorkOrder.objects.get()
    page.get_by_role("tab", name="Lịch sử").click()
    expect(page.get_by_role("link", name=order.code)).to_be_visible()
    assert_page_ok(page, "plan-history")
    page.get_by_role("button", name="Sinh lịch ngay bây giờ").click()
    expect(page.locator(".app-toast", has_text="Chưa có phiếu nào tới lượt")).to_be_visible()
    page.get_by_role("link", name=order.code).click()
    expect(page.get_by_role("link", name="Đại tu máy nghiền")).to_be_visible()
    assert_page_ok(page, "order-from-plan")


@pytest.mark.fr("FR-043")
def test_meter_rule_fields_and_limit_line(page: Page, plan: MaintenancePlan) -> None:
    enter(page, "kehoach")
    page.goto(f"/maintenance-plans/{plan.pk}/rules/meter/new/")
    expect(page.locator("#id_threshold")).to_be_visible()
    expect(page.locator("#id_start_at")).to_be_hidden()
    page.locator("#id_mode").select_option("every")
    expect(page.locator("#id_threshold")).to_be_hidden()
    expect(page.locator("#id_start_at")).to_be_visible()
    page.locator("#id_name").fill("Rung quá mức")
    choose(page, "meter", "rung", "Độ rung")
    page.get_by_role("button", name="Thêm luật", exact=True).click()
    expect(page.locator(".has-error")).to_have_count(2)
    assert_page_ok(page, "rule-meter-error")
    page.locator("#id_mode").select_option("when")
    page.locator("#id_threshold").fill("8")
    page.get_by_role("button", name="Thêm luật", exact=True).click()
    page.get_by_role("link", name="Rung quá mức", exact=True).click()
    assert_page_ok(page, "rule-meter-edit")

    MaintenancePlan.objects.filter(pk=plan.pk).update(approved=True)
    rule = MeterRule.objects.get()
    page.goto(f"/meters/{rule.meter_id}/")
    expect(page.locator("[data-timeline][data-ready] canvas").first).to_be_visible()
    # Mọi lần đọc đều dưới 8: trục phải nới ra thì đường ngưỡng mới hiện.
    top = page.evaluate(
        """() => echarts.getInstanceByDom(document.querySelector("[data-canvas]"))
            .getModel().getComponent("yAxis", 0).axis.scale.getExtent()[1]"""
    )
    assert top >= 8
    assert_page_ok(page, "meter-limit")
    page.get_by_label("Giá trị").fill("9")
    page.get_by_role("button", name="Cập nhật").click()
    expect(page.locator(".app-toast", has_text="đã sinh phiếu")).to_be_visible()


@pytest.mark.fr("FR-045")
def test_lists_and_failed_log(page: Page, plan: MaintenancePlan) -> None:
    TimeRule.objects.create(plan=plan, name="Tuần", frequency=1, anchor_at=timezone.now())
    GenerationLog.objects.create(
        plan=plan,
        kind="meter",
        rule_id=1,
        rule_name="Rung quá mức",
        result="failed",
        reason="Kế hoạch trỏ tới dự án đã đóng.",
        attempts=5,
    )
    enter(page, "kehoach")
    expect(page.get_by_text("1 lần sinh phiếu bị lỗi")).to_be_visible()
    page.goto("/lists/maintenance-plans/?view=list")
    page.locator("a:visible", has_text="Bảo dưỡng máy nghiền").first.wait_for()
    assert_page_ok(page, "plan-list")
    page.goto("/")
    page.get_by_role("link", name="Xem và xử lý").click()
    page.locator("a:visible", has_text="Rung quá mức").first.wait_for()
    assert_page_ok(page, "log-list")
    page.locator("a:visible", has_text="Rung quá mức").first.click()
    expect(page.get_by_text("ngừng tự thử lại")).to_be_visible()
    assert_page_ok(page, "log-detail")
    page.goto(f"/maintenance-plans/{plan.pk}/")
    assert_page_ok(page, "plan-detail")
    page.get_by_role("tab", name="Vật tư").click()
    assert_page_ok(page, "plan-parts")
    page.goto(f"/maintenance-plans/{plan.pk}/delete/")
    assert_page_ok(page, "plan-delete")
