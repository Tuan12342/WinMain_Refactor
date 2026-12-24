from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest
from django.contrib.auth.models import Permission

from apps.accounts.models import Employee, User
from apps.assets.models import Asset, Site
from apps.catalogs.models import ErrorType
from apps.repair_requests.forms import RepairRequestForm
from apps.repair_requests.models import RepairRequest
from tests.factories import UserFactory, grant_role, grant_workflow, make_asset, make_site

FIELDS = tuple(RepairRequestForm.base_fields)


@dataclass
class Shop:
    """Hai Site. `sender` là nhân viên sản xuất, `fixer` là nhân viên bảo trì của Site A."""

    sender: User
    fixer: User
    worker: Employee
    error_type: ErrorType
    site_a: Site
    site_b: Site
    machine: Asset
    foreign: Asset

    def values(self, **changes: Any) -> dict[str, Any]:
        """Đủ các ô bắt buộc của màn hình gửi."""
        return {
            "asset": self.machine.pk,
            "name": "Bơm rung mạnh",
            "detail": "Rung từ sáng",
            "arising_at": "2026-05-02T08:00",
            "detected_by": self.worker.pk,
            "error_type": self.error_type.pk,
        } | changes


@pytest.fixture
def shop(roles: None) -> Shop:
    sender = grant_role(UserFactory.create(username="sanxuat"), "production_staff")
    fixer = grant_workflow(grant_role(UserFactory.create(username="baotri"), "maintenance_staff"))
    worker = Employee.objects.create(name="Lê Thị Trực", user=sender)
    machine = make_asset("Máy nghiền", make_asset("Xưởng Clinker"), code="MN-01")
    foreign = make_asset("Lò hơi", make_asset("Xưởng khác"))
    return Shop(
        sender,
        fixer,
        worker,
        ErrorType.objects.create(name="Phần Điện"),
        make_site("Site A", Asset.objects.get_parent(machine), sender, fixer),
        make_site("Site B", Asset.objects.get_parent(foreign)),
        machine,
        foreign,
    )


def grant(user: User, *codenames: str) -> User:
    user.user_permissions.add(*Permission.objects.filter(codename__in=codenames))
    return User.objects.get(pk=user.pk)


def state_of(req: RepairRequest) -> str:
    return RepairRequest.objects.get(pk=req.pk).state
