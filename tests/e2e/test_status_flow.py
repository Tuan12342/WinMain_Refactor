from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from apps.accounts.models import User
from tests.factories import PASSWORD

from .conftest import assert_page_ok
from .test_login_flow import log_in

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]


def test_admin_opens_system_status(page: Page, admin: User) -> None:
    page.goto("/system/")
    log_in(page, admin.username, PASSWORD)
    expect(page.get_by_role("heading", name="Trạng thái hệ thống")).to_be_visible()
    expect(page.get_by_role("alert")).to_contain_text("Chưa có bản sao lưu nào")
    assert_page_ok(page, "system-status")
