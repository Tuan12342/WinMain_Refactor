from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command
from playwright.sync_api import Page, expect

from tests.factories import UserFactory, grant_role
from tests.inventory.reports import item, report

from .conftest import assert_page_ok
from .test_repair_request_flow import enter

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]


def test_import_report_then_look_up_stock(page: Page) -> None:
    call_command("sync_roles", stdout=StringIO())
    grant_role(UserFactory.create(username="thukho"), "admin")
    text = report(
        {
            ("T01.CT09", "Kho phụ tùng cơ"): [
                item("030101.30001.1", "Vòng bi 6205 (CT09404031)", "CAI", "12,000"),
                item("030101.30002.1", "Gối đỡ (CT09404099)", "CAI", "4,000"),
            ],
            ("T01.CT04", "Kho dầu mỡ"): [
                item("040601.30033.1", "Mỡ chịu nhiệt (CT11400001)", "KG", "20020,500")
            ],
        }
    )
    enter(page, "thukho")
    page.goto("/inventory/import/")
    assert_page_ok(page, "stock-import")
    page.locator("input[type=file]").set_input_files(
        {"name": "t01.txt", "mimeType": "text/plain", "buffer": text.encode()}
    )
    page.get_by_role("button", name="Xem trước").click()
    expect(page.get_by_text("3 vật tư chưa có")).to_be_visible()
    assert_page_ok(page, "stock-preview")
    page.get_by_role("button", name="Nạp 3 dòng tồn").click()
    expect(page.get_by_text("Đã nạp 3 dòng tồn")).to_be_visible()
    expect(page.locator(":visible", has_text="Mỡ chịu nhiệt").first).to_be_visible()
    assert_page_ok(page, "stock-list")
