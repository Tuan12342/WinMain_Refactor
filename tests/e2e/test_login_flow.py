from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.factories import PASSWORD, UserFactory

from .conftest import assert_page_ok

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]

NEW_PASSWORD = "Xi-Mang-Moi-77"


def log_in(page: Page, username: str, password: str) -> None:
    page.get_by_label("Tên đăng nhập").fill(username)
    page.get_by_label("Mật khẩu").fill(password)
    page.get_by_role("button", name="Đăng nhập").click()


def test_first_login_changes_password_then_logs_out(page: Page) -> None:
    new_user = UserFactory.create(
        must_change_password=True, last_name="Nguyễn Thị", first_name="Quỹ"
    )
    page.clock.install()
    page.goto("/")
    expect(page.get_by_role("heading", name="Đăng nhập")).to_be_visible()
    assert_page_ok(page, "login")

    log_in(page, new_user.username, "sai")
    expect(page.get_by_role("alert")).to_contain_text("không đúng")
    assert_page_ok(page, "login-error")

    log_in(page, new_user.username, PASSWORD)
    expect(page.get_by_role("heading", name="Đổi mật khẩu")).to_be_visible()
    assert_page_ok(page, "password")

    page.get_by_role("button", name="Lưu mật khẩu mới").click()
    expect(page.locator(".form-error").first).to_be_visible()
    assert_page_ok(page, "password-error")

    page.locator("#id_old_password").fill(PASSWORD)
    page.locator("#id_new_password1").fill(NEW_PASSWORD)
    page.locator("#id_new_password2").fill(NEW_PASSWORD)
    page.get_by_role("button", name="Lưu mật khẩu mới").click()
    toast = page.get_by_role("status")
    expect(toast).to_contain_text("Đã đổi mật khẩu.")
    assert_page_ok(page, "home")
    toast.get_by_role("button", name="Đóng thông báo").focus()
    page.clock.run_for(9000)
    expect(page.locator("[data-toast]")).to_have_count(1)
    page.locator("#main").focus()
    page.clock.run_for(5000)
    expect(page.locator("[data-toast]")).to_have_count(0)

    page.locator(".app-user").click()
    page.get_by_role("button", name="Đăng xuất").click()
    expect(page.get_by_role("heading", name="Đăng nhập")).to_be_visible()


def test_navigation_is_reachable_by_keyboard(page: Page) -> None:
    user = UserFactory.create()
    page.goto("/")
    log_in(page, user.username, PASSWORD)
    link = page.get_by_role("link", name="Bảng làm việc")
    opener = page.get_by_role("button", name="Mở menu")
    expect(page.get_by_role("heading", name="Bảng làm việc")).to_be_visible()
    page.wait_for_load_state("load")
    if opener.is_visible():
        expect(link).to_be_hidden()
        opener.focus()
        page.keyboard.press("Enter")
        expect(link).to_be_visible()
        # Đợi menu trượt vào hết, nếu không axe đo màu giữa lúc chuyển động.
        expect(page.locator("#sidebar.show:not(.showing)")).to_be_visible()
        assert_page_ok(page, "menu")
        page.keyboard.press("Escape")
        expect(link).to_be_hidden()
        expect(opener).to_be_focused()
    else:
        expect(link).to_have_attribute("aria-current", "page")
