from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command
from playwright.sync_api import Browser, Page, expect

from apps.accounts.models import User
from apps.assets.models import Site
from tests.factories import PASSWORD, UserFactory, grant_role, make_asset

from .conftest import VIEWPORTS, assert_page_ok, choose
from .test_login_flow import log_in

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]


@pytest.fixture
def signed_in(page: Page) -> Page:
    call_command("sync_roles", stdout=StringIO())
    grant_role(UserFactory.create(username="quantri", first_name="Trị"), "admin")
    make_asset("Máy nghiền", make_asset("Xưởng Xi măng"))
    page.goto("/")
    log_in(page, "quantri", PASSWORD)
    expect(page.get_by_role("heading", name="Bảng làm việc")).to_be_visible()
    return page


def open_menu_item(page: Page, name: str, heading: str = "") -> None:
    page.wait_for_load_state("load")
    opener = page.get_by_role("button", name="Mở menu")
    if opener.is_visible():
        opener.click()
        expect(page.locator("#sidebar.show:not(.showing)")).to_be_visible()
    menu = page.get_by_label("Menu chính")
    link = menu.get_by_role("link", name=name, exact=True)
    if not link.is_visible():
        menu.locator("details").filter(has=page.locator(f'a:text-is("{name}")')).locator(
            "summary"
        ).click()
    link.click()
    expect(page.get_by_role("heading", name=heading or name, level=1)).to_be_visible()


def test_admin_creates_site_then_user(signed_in: Page) -> None:
    page = signed_in
    open_menu_item(page, "Site")
    assert_page_ok(page, "sites")
    page.get_by_role("link", name="Thêm Site").click()
    page.get_by_label("Tên Site").fill("Site Xi măng")
    choose(page, "root", "xi mang", "Xưởng Xi măng")
    assert_page_ok(page, "site-form")
    page.get_by_role("button", name="Lưu Site").click()
    expect(page.get_by_role("status")).to_contain_text("Đã lưu Site")

    open_menu_item(page, "Người dùng")
    page.get_by_role("link", name="Thêm người dùng").click()
    page.get_by_role("button", name="Lưu người dùng").click()
    expect(page.locator(".form-error").first).to_be_visible()
    assert_page_ok(page, "user-form-error")
    page.get_by_label("Tên đăng nhập").fill("thoxay")
    page.get_by_label("Họ và tên đệm").fill("Nguyễn Thị")
    page.get_by_label("Tên", exact=True).fill("Quỹ")
    page.get_by_label("Mật khẩu ban đầu").fill("Xi-Mang-Moi-77")
    page.get_by_label("Nhập lại mật khẩu").fill("Xi-Mang-Moi-77")
    page.get_by_label("Vai trò bảo trì").select_option(label="Nhân viên bảo trì")
    page.get_by_label("Phiếu: mở phiếu").check()
    page.get_by_label("Site Xi măng").check()
    page.get_by_role("button", name="Lưu người dùng").click()
    expect(page.get_by_role("link", name="Nguyễn Thị Quỹ")).to_be_visible()
    assert_page_ok(page, "users")

    created = User.objects.get(username="thoxay")
    assert list(created.sites.all()) == [Site.objects.get(name="Site Xi măng")]
    page.get_by_role("link", name="Nguyễn Thị Quỹ").click()
    page.get_by_role("link", name="Đặt lại mật khẩu").click()
    expect(page.get_by_text("phải đổi mật khẩu")).to_be_visible()
    assert_page_ok(page, "user-password")


def test_catalog_add_and_delete(signed_in: Page) -> None:
    page = signed_in
    open_menu_item(page, "Danh mục")
    assert_page_ok(page, "catalog-index")
    page.get_by_role("link", name="Loại lỗi/mảng bảo trì").click()
    expect(page.get_by_text("Chưa có loại lỗi/mảng bảo trì nào")).to_be_visible()
    assert_page_ok(page, "catalog-empty")
    page.get_by_role("link", name="Thêm loại lỗi/mảng bảo trì").click()
    page.get_by_label("Tên", exact=True).fill("Bôi trơn")
    page.get_by_role("button", name="Lưu").click()
    page.get_by_role("link", name="Bôi trơn").click()
    assert_page_ok(page, "catalog-form")
    page.get_by_role("link", name="Xoá…").click()
    expect(page.get_by_role("link", name="Huỷ")).to_be_focused()
    assert_page_ok(page, "catalog-delete")
    page.get_by_role("button", name="Xoá loại lỗi/mảng bảo trì").click()
    expect(page.get_by_text("Chưa có loại lỗi/mảng bảo trì nào")).to_be_visible()


@pytest.mark.parametrize("page", ["desktop"], indirect=True)
def test_closed_menu_fits_the_screen(signed_in: Page) -> None:
    page = signed_in
    grant_role(User.objects.get(username="quantri"), "maintenance_manager", "asset_manager")
    page.goto("/")
    menu = page.get_by_label("Menu chính")
    rows = menu.locator(":scope > a, :scope > details > summary")
    expect(rows).to_have_count(8)
    expect(menu.locator("details[open]")).to_have_count(0)
    for row in rows.all():
        box = row.bounding_box()
        assert box is not None
        assert box["y"] + box["height"] <= VIEWPORTS["desktop"][1]
    assert page.evaluate(
        "(() => { const m = document.getElementById('sidebar');"
        " return m.scrollHeight <= m.clientHeight; })()"
    )
    menu.locator("summary", has_text="Bảo trì").focus()
    page.keyboard.press("Enter")
    expect(menu.get_by_role("link", name="Kế hoạch bảo trì")).to_be_visible()
    assert_page_ok(page, "menu-open")


def test_menu_opens_without_javascript(browser: Browser, live_server: object) -> None:
    call_command("sync_roles", stdout=StringIO())
    grant_role(UserFactory.create(username="quantri"), "admin")
    width, height = VIEWPORTS["desktop"]
    context = browser.new_context(
        base_url=str(live_server),
        java_script_enabled=False,
        viewport={"width": width, "height": height},
    )
    page = context.new_page()
    page.goto("/")
    log_in(page, "quantri", PASSWORD)
    menu = page.get_by_label("Menu chính")
    link = menu.get_by_role("link", name="Người dùng")
    expect(link).to_be_hidden()
    menu.locator("summary", has_text="Cấu hình").click()
    link.click()
    expect(page.get_by_role("heading", name="Người dùng", level=1)).to_be_visible()
    context.close()
