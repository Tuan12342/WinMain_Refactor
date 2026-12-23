from __future__ import annotations

import pytest
from django.test import Client

from apps.accounts.models import User


def test_htmx_session_expired_gets_hx_redirect(client: Client, user: User) -> None:
    client.force_login(user)
    client.session.flush()
    headers = {"HX-Request": "true", "HX-Current-URL": "http://testserver/?q=1"}
    response = client.get("/", headers=headers)
    assert response.status_code == 200
    assert response.content == b""
    assert response["HX-Redirect"] == "/accounts/login/?next=/%3Fq%3D1"


@pytest.mark.django_db
def test_htmx_redirect_ignores_current_url_of_other_host(client: Client) -> None:
    headers = {"HX-Request": "true", "HX-Current-URL": "https://evil.example/x"}
    assert client.get("/", headers=headers)["HX-Redirect"] == "/accounts/login/?next=/"
