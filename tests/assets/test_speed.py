"""Ngưỡng thời gian của kế hoạch, đo trên bộ dữ liệu mẫu 3.600 tài sản."""

from __future__ import annotations

from time import perf_counter

import pytest
from django.db import transaction
from django.test import Client

from apps.accounts.models import User
from apps.assets.demo import create_assets
from apps.assets.models import Asset

pytestmark = pytest.mark.django_db
LIMIT_SECONDS = 1


@pytest.mark.fr("FR-010")
def test_pages_open_within_a_second(client: Client, admin: User) -> None:
    with transaction.atomic():
        create_assets(admin)
    assert Asset.objects.count() == 3600
    client.force_login(admin)
    client.get("/assets/tree/")  # lần đầu còn phải nạp template
    machine = Asset.objects.filter(depth=5).first()
    assert machine is not None
    for url in (
        "/assets/tree/",
        "/assets/tree/?q=may",
        f"/assets/tree/{machine.pk}/",
        f"/assets/{machine.pk}/",
        f"/assets/{machine.pk}/tabs/history/",
        "/lists/assets/?view=list",
    ):
        start = perf_counter()
        assert client.get(url).status_code == 200
        assert perf_counter() - start < LIMIT_SECONDS, url
