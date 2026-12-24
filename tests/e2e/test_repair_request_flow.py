from __future__ import annotations

from io import StringIO

import pytest
from django.contrib.auth.models import Permission
from django.core.management import call_command
from playwright.sync_api import FilePayload, Page, expect

from apps.accounts.models import Employee, User
from apps.assets.models import Asset
from apps.catalogs.models import ErrorType, Part
from apps.core.models import Attachment
from apps.repair_requests.models import RepairRequest
from apps.repair_requests.states import State
from tests.factories import (
    PASSWORD,
    UserFactory,
    grant_role,
    make_asset,
    make_repair_request,
    make_site,
)

from .conftest import assert_page_ok, choose
from .test_asset_flow import photo
from .test_login_flow import log_in

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]


@pytest.fixture
def machine(page: Page) -> Asset:
    call_command("sync_roles", stdout=StringIO())
    sender = grant_role(UserFactory.create(username="sanxuat"), "production_staff")
    fixer = grant_role(UserFactory.create(username="baotri"), "maintenance_staff")
    fixer.user_permissions.add(Permission.objects.get(codename="wor_enter_parts"))
    Employee.objects.create(name="Lê Thị Trực", user=sender)
    Employee.objects.create(name="Nguyễn Văn Thợ", user=fixer)
    ErrorType.objects.create(name="Phần Cơ khí")
    Part.objects.create(name="Vòng bi 6205", price=120000)
    root = make_asset("Xưởng Xi măng")
    make_site("Xi măng", root, sender, fixer)
    return make_asset("Máy nghiền", root, code="MN-01")


def enter(page: Page, username: str) -> None:
    page.goto("/")
    log_in(page, username, PASSWORD)
    expect(page.get_by_role("heading", name="Bảng làm việc")).to_be_visible()
    # Nút mở menu chỉ chạy sau khi JS đã nạp xong.
    page.wait_for_load_state("load")


def test_send_request_with_photo(page: Page, machine: Asset) -> None:
    enter(page, "sanxuat")
    if page.viewport_size and page.viewport_size["width"] < 992:
        page.get_by_role("button", name="Mở menu").click()
    page.get_by_role("link", name="Gửi yêu cầu").click()
    expect(page.get_by_role("heading", name="Gửi yêu cầu sửa chữa")).to_be_visible()
    expect(page.locator(".ts-control .item", has_text="Lê Thị Trực")).to_be_visible()
    assert_page_ok(page, "request-new")

    page.get_by_role("button", name="Gửi yêu cầu").click()
    expect(page.locator(".has-error").first).to_be_visible()
    assert_page_ok(page, "request-new-errors")

    choose(page, "asset", "nghiền", "Máy nghiền")
    page.get_by_label("Tên", exact=True).fill("Bơm rung mạnh")
    page.get_by_label("Nội dung bất thường").fill("Rung và nóng từ đầu ca")
    page.get_by_label("Loại lỗi/mảng bảo trì").select_option(label="Phần Cơ khí")
    photos: list[FilePayload] = [
        {"name": f"{name}.jpg", "mimeType": "image/jpeg", "buffer": photo()}
        for name in ("may", "bom")
    ]
    page.get_by_label("Ảnh, tài liệu").set_input_files(photos)
    page.get_by_role("button", name="Gửi yêu cầu").click()
    expect(page.get_by_text("Yêu cầu mới, chờ duyệt").first).to_be_visible()
    expect(page.get_by_role("link", name="may.jpg")).to_be_visible()
    expect(page.get_by_role("button", name="Tạo phiếu công việc")).to_have_count(0)
    assert_page_ok(page, "request-sender")
    req = RepairRequest.objects.get()
    assert (req.state, req.detected_by.name) == (State.NEW, "Lê Thị Trực")
    assert Attachment.objects.for_object(req).count() == 2


def test_resolve_request_into_work_order(page: Page, machine: Asset) -> None:
    sender = User.objects.get(username="sanxuat")
    req = make_repair_request(machine, created_by=sender)
    make_repair_request(machine, "Quạt kêu", state=State.CANCELED)
    make_repair_request(machine, "Rò dầu", state=State.DRAFT)
    enter(page, "baotri")
    page.goto("/lists/repair-requests/?view=list")
    expect(page.locator("a:visible", has_text="Rò dầu")).to_be_visible()
    assert_page_ok(page, "request-list")
    page.goto("/lists/repair-requests/?view=chart")
    expect(page.locator("canvas").first).to_be_visible()

    page.goto("/lists/repair-requests/?view=list&preset=waiting")
    page.locator("a:visible", has_text="Bơm rung mạnh").click()
    page.get_by_role("button", name="Thêm vật tư").click()
    choose(page, "part", "6205", "Vòng bi 6205", prefix="parts_")
    expect(page.locator("#parts_price")).to_have_value("120000.00")
    page.locator("#parts_quantity").fill("2")
    page.locator("#lines-parts").get_by_role("button", name="Lưu vật tư").click()
    expect(page.get_by_role("button", name="Sửa Vòng bi 6205")).to_be_visible()
    page.get_by_role("button", name="Sửa Vòng bi 6205").click()
    page.locator("#parts_quantity").fill("3")
    page.locator("#lines-parts").get_by_role("button", name="Lưu vật tư").click()
    expect(page.get_by_role("button", name="Sửa Vòng bi 6205")).to_be_visible()

    choose(page, "assignee", "Thợ", "Nguyễn Văn Thợ")
    page.get_by_label("Hướng dẫn công việc").fill("Thay vòng bi, siết lại bu lông")
    assert_page_ok(page, "request-resolve")

    page.get_by_role("button", name="Khác").click()
    page.get_by_role("button", name="Huỷ yêu cầu").click()
    expect(page.get_by_role("button", name="Không, quay lại")).to_be_focused()
    assert_page_ok(page, "request-cancel-dialog")
    page.keyboard.press("Escape")

    page.get_by_role("button", name="Tạo phiếu công việc").click()
    link = page.get_by_role("link", name="WO")
    expect(link).to_be_visible()
    assert_page_ok(page, "request-with-order")
    link.click()
    expect(page.get_by_role("link", name="Bơm rung mạnh")).to_be_visible()
    req.refresh_from_db()
    order = req.work_order
    assert req.state == State.REQUESTED
    assert order.description == "Thay vòng bi, siết lại bu lông"
    assert (order.assignee.name, order.parts.get().quantity) == ("Nguyễn Văn Thợ", 3)
