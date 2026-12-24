from __future__ import annotations

import pytest
from django.test import Client

from apps.accounts.models import Employee
from tests.factories import UserFactory, grant_role, make_asset
from tests.scoping import make_two_sites

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-001")]


def test_lookup_and_export_respect_site(client: Client, roles: None) -> None:
    """Phần xuất Excel và các cách xem khác nằm ở tests/workorders/test_views.py."""
    sites = make_two_sites()
    client.force_login(sites.user_a)
    found = client.get("/lookup/assets/?q=xuong").json()["items"]
    assert found == [{"value": str(sites.site_a.root_id), "text": "Xưởng A"}]


def test_lookup_limits_and_ignores_accents(client: Client, roles: None) -> None:
    user = grant_role(UserFactory.create(), "admin")
    root = make_asset("Gốc")
    for number in range(35):
        make_asset(f"Động cơ {number}", root)
    client.force_login(user)
    assert len(client.get("/lookup/assets/?q=dong co").json()["items"]) == 30
    assert len(client.get("/lookup/assets/").json()["items"]) == 30
    Employee.objects.create(name="Đỗ Thị Hoà")
    assert client.get("/lookup/employees/?q=do thi hoa").json()["items"][0]["text"] == "Đỗ Thị Hoà"


def test_lookup_needs_permission(client: Client, roles: None) -> None:
    client.force_login(UserFactory.create())
    assert client.get("/lookup/assets/").status_code == 403
    assert client.get("/lookup/khong-co/").status_code == 404


def test_site_form_does_not_list_every_asset(client: Client, roles: None) -> None:
    client.force_login(grant_role(UserFactory.create(), "admin"))
    root = make_asset("Xưởng Xi măng")
    page = client.get("/assets/sites/new/").content.decode()
    assert "Xưởng Xi măng" not in page
    assert 'data-lookup="/lookup/assets/"' in page
    # Lỗi ở ô khác thì lựa chọn đang có vẫn còn trên form.
    page = client.post("/assets/sites/new/", {"name": "", "root": root.pk}).content.decode()
    assert "Xưởng Xi măng" in page
