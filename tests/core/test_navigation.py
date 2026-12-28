"""Menu trái: mở đúng nhóm, sáng đúng mục, không lộ nhóm người dùng không có quyền."""

from __future__ import annotations

from typing import Any

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.assets.models import Asset
from apps.planning.models import GenerationLog, MaintenancePlan
from tests.factories import UserFactory, grant_role, make_asset, make_meter, make_work_order

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("roles")]


@pytest.fixture
def admin(client: Client) -> User:
    user = grant_role(UserFactory.create(is_superuser=True), "admin")
    client.force_login(user)
    return user


@pytest.fixture
def machine(admin: User) -> Asset:
    return make_asset("Máy nghiền", by=admin)


def opened(page: Any) -> list[str]:
    return [section["label"] for section in page.context["nav_sections"] if section["is_open"]]


def current(page: Any) -> list[str]:
    sections = page.context["nav_sections"]
    return [item["label"] for section in sections for item in section["items"] if item["current"]]


def test_group_of_current_page_is_open(client: Client, machine: Asset) -> None:
    pages = {
        "/": "",
        "/lists/work-orders/?view=list": "Bảo trì",
        f"/work-orders/{make_work_order(machine).pk}/": "Bảo trì",
        f"/assets/{machine.pk}/": "Tài sản",
        f"/meters/{make_meter(machine).pk}/": "Quản lý sử dụng",
    }
    for url, group in pages.items():
        page = client.get(url)
        assert opened(page) == [group], url
        # Bảng làm việc là liên kết, không phải nhóm gập.
        assert page.content.decode().count('<details class="nav-group" open>') == bool(group), url


def test_most_specific_item_wins(client: Client, machine: Asset) -> None:
    plan = MaintenancePlan.objects.create(name="Kế hoạch", asset=machine)
    log = GenerationLog.objects.create(
        plan=plan, kind="time", rule_id=1, rule_name="Luật", result="skipped"
    )
    pages = {
        "/assets/sites/": "Site",
        f"/maintenance-plans/logs/{log.pk}/": "Nhật ký sinh phiếu",
        "/repair-requests/new/": "Gửi yêu cầu",
        "/lists/repair-requests/?view=list&preset=waiting": "Giải quyết yêu cầu",
        "/lists/repair-requests/?view=list": "Tất cả yêu cầu",
    }
    for url, label in pages.items():
        assert current(client.get(url)) == [label], url


def test_breadcrumb_links_back_from_a_child_page(client: Client, machine: Asset) -> None:
    here = client.get("/lists/assets/?view=list").context["nav_current"]
    child = client.get(f"/assets/{machine.pk}/")
    assert here["is_here"]
    assert child.context["nav_current"] == {**here, "is_here": False}
    assert '<a href="/lists/assets/">Tất cả tài sản</a>' in child.content.decode()


def test_hidden_section_does_not_leak(client: Client) -> None:
    client.force_login(grant_role(UserFactory.create(), "asset_staff"))
    page = client.get("/")
    assert "Bảo trì" not in [section["label"] for section in page.context["nav_sections"]]
