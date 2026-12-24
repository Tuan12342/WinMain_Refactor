from __future__ import annotations

from dataclasses import dataclass

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.assets.models import Asset, Site
from tests.factories import UserFactory, grant_role, make_asset, make_site


@dataclass
class Yard:
    """Site A của `staff` có một máy; `foreign` nằm ở Site B."""

    staff: User
    site: Site
    root: Asset
    machine: Asset
    foreign: Asset

    def url(self, path: str = "") -> str:
        return f"/assets/{self.machine.pk}/{path}"

    def foreign_url(self, path: str = "") -> str:
        return f"/assets/{self.foreign.pk}/{path}"


@pytest.fixture
def yard(client: Client, roles: None) -> Yard:
    staff = grant_role(UserFactory.create(username="taisan"), "asset_staff", "maintenance_staff")
    root = make_asset("Xưởng A", code="XA")
    machine = make_asset("Máy nghiền", root, code="M1", serial="SR-9")
    foreign = make_asset("Máy bí mật", make_asset("Xưởng B"), code="M2")
    site = make_site("A", root, staff)
    client.force_login(staff)
    return Yard(staff, site, root, machine, foreign)
