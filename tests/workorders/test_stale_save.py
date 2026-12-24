from __future__ import annotations

import json
from typing import Any

import pytest
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.workorders.statuses import Status
from tests.factories import grant_role, make_asset, make_site, make_work_order

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-023")]


def page_data(context: Any) -> dict[str, Any]:
    form = context["form"]
    values = {name: form[name].value() for name in json.loads(context["original"])}
    # Ô trống và ô không đánh dấu thì trình duyệt không gửi; số 0 thì có.
    kept = {k: v for k, v in values.items() if v is not None and v is not False}
    return kept | {name: context[name] for name in ("version", "original", "shown")}


def test_second_save_keeps_the_other_persons_changes(
    client: Client, user: User, roles: None
) -> None:
    root = make_asset("Xưởng")
    make_site("A", root, user)
    order = make_work_order(root, "Thay dầu", Status.DRAFT)
    client.force_login(grant_role(user, "maintenance_manager"))
    url = reverse("workorders:detail", args=[order.pk])

    mine = page_data(client.get(url).context) | {"overview": "của tôi"}
    theirs = page_data(client.get(url).context) | {"name": "Thay dầu hộp số", "progress": 40}
    assert client.post(url, theirs).status_code == 302
    refused = client.post(url, mine)
    assert "vừa được người khác sửa" in refused.content.decode()
    assert client.post(url, page_data(refused.context)).status_code == 302
    order.refresh_from_db()
    assert (order.name, order.overview) == ("Thay dầu hộp số", "của tôi")
    assert order.progress == 40
