from __future__ import annotations

from unittest.mock import patch

import pytest
from django.db import OperationalError
from django.test import Client
from pytest_django import DjangoAssertNumQueries

from apps.accounts.models import User


@pytest.mark.django_db
def test_healthz_ok_without_login(client: Client) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "no-store" in response["Cache-Control"]


def test_healthz_does_not_read_session(
    client: Client, user: User, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    client.force_login(user)
    with django_assert_num_queries(1):
        client.get("/healthz")


def test_healthz_reports_database_down(client: Client) -> None:
    # Mất DB thật được kiểm bằng tay khi dừng container; ở đây chỉ kiểm mã trả về.
    with patch("apps.core.views.connection.cursor", side_effect=OperationalError("bí mật")):
        response = client.get("/healthz")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unavailable"}
