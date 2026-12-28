from __future__ import annotations

import re
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.db.models.functions import Length
from django.utils import timezone
from playwright.sync_api import Page, Route, expect

from apps.accounts.models import Employee, User
from apps.assets.models import Asset
from apps.catalogs.models import WorkOrderStatus
from apps.workorders.models import WorkOrder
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

from .conftest import VIEWPORTS, assert_page_ok, choose, network_down
from .test_login_flow import log_in

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]
LIST_URL = "/lists/work-orders/"


@pytest.fixture
def signed_in(page: Page) -> Page:
    call_command("sync_roles", stdout=StringIO())
    user = grant_role(UserFactory.create(username="quanly", first_name="Lý"), "maintenance_manager")
    root = make_asset("Xưởng Xi măng")
    machine = make_asset("Máy nghiền", root)
    make_site("Xi măng", root, user)
    make_orders(machine)
    page.goto("/")
    log_in(page, "quanly", PASSWORD)
    expect(page.get_by_role("heading", name="Bảng làm việc")).to_be_visible()
    return page


def make_orders(machine: Asset) -> None:
    now = timezone.now()
    late = {"planned_start": now - timedelta(days=3), "planned_end": now - timedelta(days=2)}
    soon = {"planned_start": now, "planned_end": now + timedelta(days=2)}
    make_work_order(machine, "Thay dầu hộp số", Status.OPEN, **late)
    make_work_order(machine, "Kiểm tra vòng bi", Status.OPEN, generated_open=True, **soon)
    make_work_order(machine, "Vệ sinh lọc bụi", Status.REQUESTED, **soon)
    make_work_order(machine, "Căn chỉnh băng tải", Status.DONE, **late)
    make_work_order(machine, "Phiếu chưa có ngày", Status.DRAFT)


def visible_link(page: Page, name: str) -> None:
    expect(page.get_by_text(name).locator("visible=true").first).to_be_visible()


def test_filter_group_and_save(signed_in: Page) -> None:
    page = signed_in
    page.goto(f"{LIST_URL}?view=list")
    visible_link(page, "Thay dầu hộp số")
    assert_page_ok(page, "orders-list")

    page.get_by_text("Bộ lọc và nhóm").click()
    choose(page, "status", "Mở", "Mở")
    page.keyboard.press("Escape")
    choose(page, "asset", "may nghien", "Máy nghiền")
    assert_page_ok(page, "orders-filter")
    page.get_by_label("Nhóm cấp 1").select_option(label="Tình trạng")
    page.get_by_label("Nhóm cấp 2").select_option(label="Tháng")
    page.get_by_role("button", name="Áp dụng").click()
    expect(page).to_have_url(re.compile("group=status,start_month"))
    expect(page.get_by_text("2 phiếu").first).to_be_visible()

    page.locator(".group > summary").first.click()
    inner = page.locator(".group .group > summary").first
    inner.click()
    expect(page.locator(".group .group tbody tr").first).to_be_visible()
    assert_page_ok(page, "orders-groups")

    page.get_by_role("button", name="Bộ lọc đã lưu").click()
    page.get_by_label("Lưu bộ lọc đang xem").fill("Phiếu máy nghiền")
    page.get_by_label("Mở mặc định").check()
    page.wait_for_timeout(300)  # hiệu ứng của ô đánh dấu
    assert_page_ok(page, "orders-save-filter")
    page.get_by_role("button", name="Lưu bộ lọc", exact=True).click()
    expect(page.get_by_role("status")).to_contain_text("Đã lưu bộ lọc")
    page.goto(LIST_URL)
    expect(page).to_have_url(re.compile("group=status,start_month"))
    page.get_by_role("link", name=re.compile("Bỏ điều kiện Trạng thái")).click()
    expect(page).not_to_have_url(re.compile("[?&]status="))


def test_tabs_open_their_rows(signed_in: Page) -> None:
    page = signed_in
    page.goto(f"{LIST_URL}?view=list&q=e")
    tabs = page.get_by_label("Nhóm phiếu").get_by_role("link")
    # Người này không có quyền duyệt nên không có tab "Chờ tôi duyệt".
    expect(tabs).to_have_count(7)
    for number in range(7):
        tab = tabs.nth(number)
        _, count = tab.inner_text().rsplit(maxsplit=1)
        tab.click()
        expect(tabs.nth(number)).to_have_attribute("aria-current", "true")
        expect(tabs.nth(number)).to_be_in_viewport()
        expect(page).to_have_url(re.compile("q=e"))
        if count == "0":
            expect(page.get_by_text("Không có phiếu nào khớp")).to_be_visible()
        else:
            expect(page.locator(".list-footer")).to_contain_text(f"trong {count}")
        assert_page_ok(page, f"orders-tab-{number}")


def test_backlog_and_wider_approvals(signed_in: Page) -> None:
    page = signed_in
    manager = grant_workflow(User.objects.get(username="quanly"))
    order = WorkOrder.objects.get(name="Thay dầu hộp số")
    WorkOrder.objects.filter(pk=order.pk).update(is_backlog=True)
    other = UserFactory.create()
    make_work_order(order.asset, "Chờ tôi mở", Status.CHECKED, approver=manager)
    make_work_order(order.asset, "Chờ người khác mở", Status.CHECKED, approver=other)

    page.goto(f"{LIST_URL}?view=list")
    page.get_by_label("Nhóm phiếu").get_by_role("link", name="Tồn từ web cũ").click()
    visible_link(page, "Thay dầu hộp số")
    assert_page_ok(page, "orders-backlog")
    page.goto(f"/work-orders/{order.pk}/")
    expect(page.locator(".tone-backlog-badge")).to_have_text("Tồn từ web cũ")
    assert_page_ok(page, "order-backlog-detail")

    page.goto(f"{LIST_URL}?view=list")
    page.get_by_label("Nhóm phiếu").get_by_role("link", name="Chờ tôi duyệt").click()
    visible_link(page, "Chờ tôi mở")
    expect(page.get_by_text("Chờ người khác mở")).to_have_count(0)
    assert_page_ok(page, "orders-awaiting-me")
    page.get_by_role("link", name="Xem tất cả phiếu tôi được duyệt").click()
    visible_link(page, "Chờ người khác mở")
    assert_page_ok(page, "orders-awaiting-all")


@pytest.mark.parametrize("page", ["desktop"], indirect=True)
def test_work_order_table_fits_the_screen(signed_in: Page) -> None:
    page = signed_in
    machine = Asset.objects.get(name="Máy nghiền")
    worker = Employee.objects.create(name="Nguyễn Hoàng Phương Thảo Nguyên")
    # Nhãn trạng thái dài nhất cùng tên phiếu và tên người dài.
    label = WorkOrderStatus.objects.annotate(size=Length("name")).latest("size")
    make_work_order(
        machine,
        "Kiểm tra, vệ sinh và căn chỉnh toàn bộ hệ thống băng tải cấp liệu số 3 trước mùa mưa",
        label.code,
        assignee=worker,
        planned_end=timezone.now() - timedelta(days=200),
        generated_open=True,
    )
    page.goto(f"{LIST_URL}?view=list")
    headers = page.locator(".table-scroll.is-main thead th")
    expect(headers).to_have_count(6)
    width = VIEWPORTS["desktop"][0]
    for header in headers.all():
        box = header.bounding_box()
        assert box is not None
        assert box["x"] + box["width"] <= width
    assert page.locator(".table-scroll.is-main").evaluate("e => e.scrollWidth <= e.clientWidth")
    expect(page.locator(".list-footer")).to_be_in_viewport(ratio=1)
    assert_page_ok(page, "orders-table")


@pytest.mark.parametrize("page", ["mobile"], indirect=True)
def test_first_order_is_visible_on_phone(signed_in: Page) -> None:
    page = signed_in
    page.goto(f"{LIST_URL}?view=list")
    box = page.locator(".table-scroll.is-main tbody tr").first.bounding_box()
    assert box is not None
    assert box["y"] + box["height"] <= VIEWPORTS["mobile"][1]


def test_kanban_calendar_and_chart(signed_in: Page) -> None:
    page = signed_in
    page.goto(f"{LIST_URL}?view=kanban")
    expect(page.locator(".kanban-cards:has(.card-item)")).to_have_count(4)
    assert_page_ok(page, "orders-kanban")
    views = page.get_by_label("Cách xem")
    views.get_by_role("link", name="Lịch").click()
    expect(page.get_by_text("Kiểm tra vòng bi").first).to_be_visible()
    expect(page.locator("#calendar-error")).to_be_hidden()
    assert_page_ok(page, "orders-calendar")
    views.get_by_role("link", name="Biểu đồ").click()
    expect(page.locator("#chart canvas")).to_be_visible()
    page.locator("#chart").hover()
    assert_page_ok(page, "orders-chart")


def test_detail_and_chatter(signed_in: Page) -> None:
    page = signed_in
    page.goto(f"{LIST_URL}?view=list&q=hộp số")
    page.get_by_role("link", name=re.compile("^WO")).locator("visible=true").click()
    expect(page.get_by_role("heading", name="Thay dầu hộp số")).to_be_visible()
    page.get_by_label("Bình luận").fill("Đã đặt dầu, chờ giao")
    page.get_by_role("button", name="Gửi bình luận").click()
    expect(page.locator(".history")).to_contain_text("Đã đặt dầu, chờ giao")
    page.get_by_role("button", name="Theo dõi", exact=True).click()
    expect(page.get_by_role("button", name="Bỏ theo dõi")).to_be_visible()
    page.locator("#chatter input[type=file]").set_input_files(
        {"name": "bien-ban.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7 thu"}
    )
    page.get_by_role("button", name="Đính kèm file").click()
    expect(page.get_by_role("link", name="bien-ban.pdf")).to_be_visible()
    page.locator("#chatter input[type=file]").set_input_files(
        {"name": "gia.pdf", "mimeType": "application/pdf", "buffer": b"MZ"}
    )
    page.get_by_role("button", name="Đính kèm file").click()
    expect(page.locator("#chatter .form-error")).to_be_visible()
    assert_page_ok(page, "order-detail")


def test_my_order_is_two_clicks_from_home(page: Page) -> None:
    call_command("sync_roles", stdout=StringIO())
    fixer = grant_role(UserFactory.create(username="baotri"), "maintenance_staff")
    machine = make_asset("Máy nghiền", make_asset("Xưởng Xi măng"))
    make_site("Xi măng", Asset.objects.get(name="Xưởng Xi măng"), fixer)
    mine = Employee.objects.create(name="Nguyễn Văn Thợ", user=fixer)
    order = make_work_order(machine, "Thay phớt bơm", Status.IN_PROGRESS, assignee=mine)
    page.goto("/")
    log_in(page, "baotri", PASSWORD)
    page.get_by_role("link", name="Việc của tôi", exact=True).click()
    page.get_by_role("link", name=order.code).locator("visible=true").click()
    expect(page.get_by_role("heading", name="Thay phớt bơm", level=1)).to_be_visible()
    assert page.url.endswith(f"/work-orders/{order.pk}/")


def test_import_csv_preview(signed_in: Page) -> None:
    page = signed_in
    page.goto("/import/work-orders/")
    assert_page_ok(page, "import-form")

    def upload(rows: str) -> None:
        data = f"Tên,Tài sản\n{rows}".encode()
        page.locator("input[type=file]").set_input_files(
            {"name": "phieu.csv", "mimeType": "text/csv", "buffer": data}
        )
        page.get_by_role("button", name="Xem trước").click()

    upload("Thay lọc,Không có\n")
    expect(page.get_by_role("alert")).to_contain_text("1 trong 1 dòng có lỗi")
    assert_page_ok(page, "import-errors")
    upload("Thay lọc,Xưởng Xi măng / Máy nghiền\n")
    expect(page.get_by_text("1 dòng hợp lệ")).to_be_visible()
    assert_page_ok(page, "import-preview")
    page.get_by_role("button", name=re.compile("^Nhập 1")).click()
    expect(page.get_by_role("status")).to_contain_text("Đã nhập 1")


def test_failed_requests_are_reported_and_can_be_retried(signed_in: Page) -> None:
    page = signed_in
    page.goto(f"{LIST_URL}?view=list&group=status")
    group = page.locator(".group").first
    with network_down(page, "**/group/**"):
        group.locator("summary").click()
        expect(group.get_by_role("alert")).to_contain_text("Không tải được nhóm này")
        assert_page_ok(page, "orders-group-failed")
    group.get_by_role("button", name="Thử lại").click()
    expect(group.locator("tbody tr").first).to_be_visible()
    expect(group.get_by_role("alert")).to_have_count(0)

    page.goto(f"{LIST_URL}?view=list&q=hộp số")
    page.get_by_role("link", name=re.compile("^WO")).locator("visible=true").click()
    page.get_by_label("Bình luận").fill("Chưa gửi được")
    with network_down(page, "**/comment/", status=500):
        page.get_by_role("button", name="Gửi bình luận").click()
        expect(page.get_by_role("alert")).to_contain_text("Chưa thực hiện được")
        expect(page.get_by_label("Bình luận")).to_have_value("Chưa gửi được")
    page.get_by_role("button", name="Gửi bình luận").click()
    expect(page.locator(".history")).to_contain_text("Chưa gửi được")
    expect(page.get_by_role("alert")).to_have_count(0)


def test_retyping_an_earlier_search_asks_the_server_again(signed_in: Page) -> None:
    page = signed_in
    page.goto(f"{LIST_URL}?view=list")
    page.get_by_text("Bộ lọc và nhóm").click()
    box = page.locator("#id_asset-ts-control")
    options = page.locator("#id_asset-ts-dropdown").get_by_role("option")
    for text, count in (("may nghien", 1), ("khong co", 0), ("may nghien", 1)):
        box.fill(text)
        expect(options.filter(has_text="Máy nghiền")).to_have_count(count)


def test_moving_fast_between_pickers_keeps_the_typed_text(signed_in: Page) -> None:
    page = signed_in
    page.goto(f"{LIST_URL}?view=list")
    page.get_by_text("Bộ lọc và nhóm").click()
    choose(page, "status", "Mở", "Mở")
    page.keyboard.press("Escape")
    box = page.locator("#id_asset-ts-control")
    box.fill("may nghien")
    page.wait_for_timeout(600)  # quá 300 ms mà ô trước từng dùng để giành lại con trỏ
    expect(box).to_be_focused()
    expect(box).to_have_value("may nghien")


def test_slow_replies_do_not_leave_results_of_another_search(signed_in: Page) -> None:
    page = signed_in
    page.goto(f"{LIST_URL}?view=list")
    page.get_by_text("Bộ lọc và nhóm").click()
    held: list[Route] = []
    slow = True
    page.route(
        "**/lookup/assets/**", lambda route: held.append(route) if slow else route.continue_()
    )
    box = page.locator("#id_asset-ts-control")
    for text in ("may nghien", "khong co", "may nghien"):
        box.fill(text)
        page.wait_for_timeout(400)  # quá thời gian chờ gõ nên mỗi từ đã được gửi đi
    assert len(held) >= 2
    slow = False
    for route in held:
        route.continue_()
    options = page.locator("#id_asset-ts-dropdown").get_by_role("option")
    expect(options.filter(has_text="Máy nghiền")).to_have_count(1)

    options.filter(has_text="Máy nghiền").click()
    expect(box).to_have_value("")
    expect(options.filter(has_text="Không tìm thấy")).to_have_count(0)
    expect(options.first).to_be_visible()
