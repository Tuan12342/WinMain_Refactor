from __future__ import annotations

import re
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone
from playwright.sync_api import Locator, Page, expect

from apps.catalogs.models import Part, Task, TaskGroup, WorkOrderStatus
from apps.workorders.models import DowntimeHistory, WorkOrder
from apps.workorders.statuses import Status
from tests.factories import (
    PASSWORD,
    UserFactory,
    grant_role,
    grant_workflow,
    make_asset,
    make_site,
    make_work_order,
)

from .conftest import VIEWPORTS, assert_page_ok, choose, refused_requests
from .test_login_flow import log_in

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]
BOARD = "/lists/work-orders/?view=kanban"


@pytest.fixture
def signed_in(page: Page) -> Page:
    call_command("sync_roles", stdout=StringIO())
    user = grant_role(UserFactory.create(username="quanly"), "maintenance_manager")
    grant_workflow(user)
    root = make_asset("Xưởng Xi măng")
    machine = make_asset("Máy nghiền", root)
    make_site("Xi măng", root, user)
    make_work_order(machine, "Thay dầu hộp số", Status.OPEN)
    Part.objects.create(name="Vòng bi 6205", price=150000)
    task = Task.objects.create(name="Bôi trơn", method="Bơm mỡ", estimate_hours=2)
    task.groups.add(TaskGroup.objects.create(name="Bảo dưỡng tháng"))
    page.goto("/")
    log_in(page, "quanly", PASSWORD)
    expect(page.get_by_role("heading", name="Bảng làm việc")).to_be_visible()
    return page


def is_wide(page: Page) -> bool:
    size = page.viewport_size
    return size is not None and size["width"] > 1000


def drag(page: Page, card: Locator, column: Locator) -> None:
    """Kéo như người thật: nhấn, đi nhiều bước, thả."""
    # Cuộn vừa đủ thấy cột đích, để thẻ còn nằm trong bảng; nắm mép phải là phần khuất sau cùng.
    column.evaluate("e => e.scrollIntoView({ block: 'nearest', inline: 'nearest' })")
    start, end = card.bounding_box(), column.bounding_box()
    assert start is not None
    assert end is not None
    page.mouse.move(start["x"] + start["width"] - 40, start["y"] + start["height"] - 20)
    page.mouse.down()
    page.mouse.move(start["x"] + start["width"] - 20, start["y"] + start["height"] - 10, steps=5)
    page.mouse.move(end["x"] + end["width"] / 2, end["y"] + 30, steps=15)
    page.wait_for_timeout(100)
    page.mouse.up()


def expect_status(page: Page, status: int) -> None:
    label = str(WorkOrderStatus.objects.get(code=status))
    expect(page.locator(".order-title .badge").first).to_have_text(label)


def press(page: Page, name: str) -> None:
    page.locator(".order-actions").get_by_role("button", name=name, exact=True).click()


def open_order(page: Page, name: str = "Thay dầu hộp số") -> WorkOrder:
    order = WorkOrder.objects.get(name=name)
    page.goto(f"/work-orders/{order.pk}/")
    return order


@pytest.mark.fr("FR-032")
def test_full_life_of_an_order(signed_in: Page) -> None:
    """Tạo → kiểm tra → mở → thực hiện → yêu cầu đóng → từ chối → làm lại → đóng."""
    page = signed_in
    page.goto("/work-orders/new/")
    page.get_by_label("Tên", exact=True).fill("Thay vòng bi")
    choose(page, "asset", "may nghien", "Máy nghiền")
    assert_page_ok(page, "order-create")
    page.get_by_role("button", name="Tạo phiếu").click()
    expect_status(page, Status.DRAFT)
    assert_page_ok(page, "order-draft")

    press(page, "Xác nhận đã kiểm tra, gửi duyệt mở")
    expect_status(page, Status.CHECKED)
    press(page, "Xác nhận mở phiếu")
    expect_status(page, Status.OPEN)
    press(page, "Thực hiện bảo trì")
    expect_status(page, Status.IN_PROGRESS)
    expect(page.locator(".order-steps [aria-current=step]")).to_contain_text("Thực hiện")
    if is_wide(page):
        tabs = page.get_by_role("tablist").bounding_box()
        assert tabs is not None
        assert tabs["y"] + tabs["height"] <= VIEWPORTS["desktop"][1]

    press(page, "Gửi yêu cầu đóng phiếu")
    expect(page.get_by_role("alert")).to_contain_text("ngày kết thúc thực tế")
    assert_page_ok(page, "order-refused")
    start = timezone.localtime() - timedelta(hours=6)
    for label, moment in (
        ("Ngày bắt đầu thực tế", start),
        ("Ngày kết thúc thực tế", start + timedelta(hours=5)),
        ("Ngày bắt đầu dừng máy", start),
        ("Ngày kết thúc dừng máy", start + timedelta(hours=4)),
    ):
        page.get_by_label(label, exact=True).fill(f"{moment:%Y-%m-%dT%H:%M}")
    page.get_by_label("Tự động liên kết lịch sử dừng máy").check()
    press(page, "Gửi yêu cầu đóng phiếu")
    expect(page.get_by_role("alert")).to_contain_text("Sửa các ô được đánh dấu")
    assert_page_ok(page, "order-field-errors")
    page.get_by_label("Thời gian sửa (giờ)").fill("3")
    press(page, "Gửi yêu cầu đóng phiếu")
    expect_status(page, Status.WAITING_CLOSE)

    press(page, "Từ chối đóng phiếu")
    expect_status(page, Status.CLOSE_REFUSED)
    press(page, "Thực hiện bảo trì")
    expect_status(page, Status.IN_PROGRESS)
    press(page, "Gửi yêu cầu đóng phiếu")
    expect_status(page, Status.WAITING_CLOSE)
    press(page, "Xác nhận đóng phiếu")
    expect_status(page, Status.DONE)
    assert_page_ok(page, "order-closed")
    assert DowntimeHistory.objects.get(is_void=False).work_order.name == "Thay vòng bi"
    page.goto("/lists/downtime/?view=chart")
    expect(page.locator("#chart canvas")).to_be_visible()
    assert_page_ok(page, "downtime-chart")


@pytest.mark.fr("FR-035")
def test_lines_are_edited_in_place(signed_in: Page) -> None:
    page = signed_in
    order = open_order(page)
    page.get_by_role("tab", name="Vật tư").click()
    page.get_by_role("button", name="Thêm vật tư").click()
    box = page.locator("#parts_part-ts-control")
    expect(box).to_be_focused()
    box.fill("6205")
    options = page.locator("#parts_part-ts-dropdown").get_by_role("option")
    options.filter(has_text="Vòng bi 6205").click()
    # Giá điền sẵn từ danh mục, con trỏ sang ô kế tiếp.
    expect(page.get_by_label("Giá", exact=True)).to_have_value("150000.00")
    expect(page.get_by_label("SL", exact=True)).to_be_focused()
    page.get_by_label("SL", exact=True).fill("2")
    page.get_by_label("SL thực tế").fill("3")
    assert_page_ok(page, "order-line-form")
    page.get_by_role("button", name="Lưu vật tư").click()
    expect(page.locator("#order-costs")).to_contain_text("300,000")
    expect(page.locator("#order-costs")).to_contain_text("450,000")
    expect(page.get_by_role("button", name="Thêm vật tư")).to_be_focused()
    assert_page_ok(page, "order-lines")

    page.get_by_role("button", name="Xoá Vòng bi 6205").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_role("button", name="Không, quay lại")).to_be_focused()
    page.keyboard.press("Escape")
    assert order.parts.count() == 1
    page.get_by_role("button", name="Xoá Vòng bi 6205").click()
    dialog.get_by_role("button", name="Xoá", exact=True).click()
    expect(page.get_by_text("Chưa có vật tư nào.")).to_be_visible()

    # Lưu phiếu xong vẫn ở tab đang mở.
    page.locator(".order-actions").get_by_role("button", name="Lưu phiếu").click()
    expect(page.get_by_role("tab", name="Vật tư")).to_have_attribute("aria-selected", "true")


@pytest.mark.fr("FR-037")
def test_task_groups_fill_the_task_table(signed_in: Page) -> None:
    page = signed_in
    order = open_order(page)
    WorkOrder.objects.filter(pk=order.pk).update(
        status=WorkOrderStatus.objects.get(code=Status.DRAFT)
    )
    page.reload()
    page.get_by_role("tab", name="Công việc").click()
    page.locator("#id_groups-ts-control").fill("tháng")
    page.locator("#id_groups-ts-dropdown").get_by_role("option").first.click()
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Cập nhật công việc chi tiết").click()
    expect(page.get_by_text("Đã thêm 1 công việc.")).to_be_visible()
    expect(page.locator("#lines-tasks tbody")).to_contain_text("Bơm mỡ")
    assert_page_ok(page, "order-tasks")


def test_dangerous_action_asks_with_focus_on_the_safe_button(signed_in: Page) -> None:
    page = signed_in
    open_order(page)
    page.get_by_role("button", name="Khác").click()
    page.get_by_role("button", name="Huỷ phiếu (bỏ qua)").click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_contain_text("rời danh sách Chưa hoàn thành")
    expect(dialog.get_by_role("button", name="Không, quay lại")).to_be_focused()
    assert_page_ok(page, "order-confirm")
    page.keyboard.press("Enter")
    expect(dialog).to_be_hidden()
    expect(page.get_by_role("button", name="Khác")).to_be_focused()
    expect_status(page, Status.OPEN)
    page.get_by_role("button", name="Khác").click()
    page.get_by_role("button", name="Huỷ phiếu (bỏ qua)").click()
    dialog.get_by_role("button", name="Huỷ phiếu (bỏ qua)").click()
    expect_status(page, Status.CANCELLED)


@pytest.mark.fr("FR-039")
def test_board_moves_cards_by_drag_and_by_menu(signed_in: Page) -> None:
    page = signed_in
    page.goto(BOARD)

    def column(code: int) -> str:
        pk = WorkOrderStatus.objects.get(code=code).pk
        return f'.kanban-cards[data-column="{pk}"]'

    card = page.locator(".card-item")
    if is_wide(page):
        drag(page, card, page.locator(column(Status.IN_PROGRESS)))
        expect(page.locator(f"{column(Status.IN_PROGRESS)} .card-item")).to_have_count(1)
        expect(page.get_by_role("status")).to_contain_text("chuyển sang")
        with refused_requests():
            drag(page, card, page.locator(column(Status.WAITING_REASSIGN)))
            page.wait_for_timeout(300)
            drag(page, card, page.locator(column(Status.CANCELLED)))
            page.get_by_role("dialog").get_by_role("button", name="Không, quay lại").click()
        expect(page.locator(f"{column(Status.WAITING_REASSIGN)} .card-item")).to_have_count(1)
    else:
        page.get_by_role("button", name=re.compile("^Chuyển trạng thái WO")).click()
        assert_page_ok(page, "board-menu")
        page.get_by_role("button", name="Thực hiện bảo trì").click()
        expect(page.locator(f"{column(Status.IN_PROGRESS)} .card-item")).to_have_count(1)
        page.get_by_role("button", name=re.compile("^Chuyển trạng thái WO")).click()
        with refused_requests():
            page.get_by_role("button", name="Đề xuất phân công lại").click()
            page.wait_for_timeout(300)


@pytest.mark.fr("FR-039")
def test_moving_a_card_updates_tab_counts(signed_in: Page) -> None:
    page = signed_in
    page.goto(f"{BOARD}&preset=unfinished")
    expect(page.locator(".list-count")).to_contain_text("1 phiếu")
    finished = page.get_by_role("link", name=re.compile("^Đã hoàn thành"))
    expect(finished.locator(".tab-count")).to_have_text("0")
    page.get_by_role("button", name=re.compile("^Chuyển trạng thái WO")).click()
    page.get_by_role("button", name="Huỷ phiếu (bỏ qua)").click()
    page.get_by_role("dialog").get_by_role("button", name="Chuyển trạng thái").click()
    expect(finished.locator(".tab-count")).to_have_text("1")
    expect(page.locator(".list-count")).to_contain_text("0 phiếu")


@pytest.mark.fr("FR-039")
def test_refused_card_returns_with_the_reason(signed_in: Page) -> None:
    page = signed_in
    if not is_wide(page):
        pytest.skip("kéo thả bằng chuột")
    order = WorkOrder.objects.get()
    make_work_order(order.asset, "Đang chạy", Status.IN_PROGRESS)
    page.goto(BOARD)
    pks = {status.code: status.pk for status in WorkOrderStatus.objects.all()}
    card = page.locator(".card-item", has_text="Đang chạy")
    home = page.locator(f'.kanban-cards[data-column="{pks[Status.IN_PROGRESS]}"]')
    with refused_requests():
        drag(page, card, page.locator(f'.kanban-cards[data-column="{pks[Status.OPEN]}"]'))
        expect(page.get_by_role("alert")).to_contain_text("Không chuyển phiếu")
        expect(home.locator(".card-item")).to_have_count(1)
        drag(page, card, page.locator(f'.kanban-cards[data-column="{pks[Status.WAITING_CLOSE]}"]'))
        expect(page.get_by_role("alert")).to_contain_text("ngày kết thúc thực tế")
        expect(home.locator(".card-item")).to_have_count(1)
    assert_page_ok(page, "board-refused")


def test_settings_and_side_lists(signed_in: Page) -> None:
    page = signed_in
    page.goto("/settings/")
    assert_page_ok(page, "general-settings")
    page.get_by_role("button", name="Lưu cấu hình").click()
    expect(page.get_by_role("status")).to_contain_text("Đã lưu cấu hình chung")
    order = WorkOrder.objects.get()
    order.tasks.create(task=Task.objects.get(), estimate_hours=2, actual_hours=3)
    order.parts.create(part=Part.objects.get(), quantity=1, actual_quantity=2, price=5)
    for key in ("work-order-tasks", "work-order-parts"):
        page.goto(f"/lists/{key}/?view=list")
        expect(page.get_by_text(order.code).locator("visible=true").first).to_be_visible()
        assert_page_ok(page, key)
