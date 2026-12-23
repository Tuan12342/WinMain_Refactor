from __future__ import annotations

import pytest
from django.test import Client

from apps.accounts.models import User
from tests.factories import PASSWORD
from tests.urls import all_view_names, sample_url

LOGIN = "/accounts/login/"
PUBLIC_VIEWS = {"accounts:login", "accounts:logout", "core:healthz"}


@pytest.mark.django_db
@pytest.mark.parametrize("view_name", [n for n in all_view_names() if n not in PUBLIC_VIEWS])
def test_anonymous_redirected(client: Client, view_name: str) -> None:
    url = sample_url(view_name)
    response = client.get(url)
    assert response.status_code == 302
    assert response["Location"] == f"{LOGIN}?next={url}"


def test_login_then_logout(client: Client, user: User) -> None:
    response = client.post(LOGIN, {"username": user.username, "password": PASSWORD})
    assert response.status_code == 302
    assert response["Location"] == "/"
    assert client.get("/").status_code == 200

    response = client.post("/accounts/logout/")
    assert response["Location"] == LOGIN
    assert client.get("/").status_code == 302


def test_logout_after_session_expired_leads_back_to_working_login(
    client: Client, user: User
) -> None:
    client.force_login(user)
    client.session.flush()
    login_url = client.post("/accounts/logout/")["Location"]
    data = {"username": user.username, "password": PASSWORD}
    assert client.post(login_url, data, follow=True).status_code == 200


@pytest.mark.django_db
def test_anonymous_post_does_not_come_back_by_get(client: Client) -> None:
    assert client.post("/accounts/password/")["Location"] == LOGIN


def test_logout_rejects_get(client: Client, user: User) -> None:
    client.force_login(user)
    assert client.get("/accounts/logout/").status_code == 405


def test_login_ignores_external_next(client: Client, user: User) -> None:
    data = {"username": user.username, "password": PASSWORD, "next": "https://evil.example/"}
    assert client.post(LOGIN, data)["Location"] == "/"


def test_same_error_for_wrong_password_and_unknown_or_inactive_user(
    client: Client, user: User
) -> None:
    inactive = User.objects.create_user("nghiviec", password=PASSWORD, is_active=False)
    pages = [
        client.post(LOGIN, {"username": name, "password": password})
        for name, password in (
            (user.username, "sai"),
            ("khong-ton-tai", "sai"),
            (inactive.username, PASSWORD),
        )
    ]
    errors = {str(page.context["form"].non_field_errors()) for page in pages}
    assert len(errors) == 1
    assert "không đúng" in errors.pop()


def test_csrf_failure_shows_vietnamese_page() -> None:
    response = Client(enforce_csrf_checks=True).post(LOGIN, {"username": "a", "password": "b"})
    assert response.status_code == 403
    assert "Phiên làm việc đã hết hạn" in response.content.decode()


def test_full_name_puts_family_name_first() -> None:
    assert User(last_name="Nguyễn Thị", first_name="Quỹ").get_full_name() == "Nguyễn Thị Quỹ"
    assert User(first_name="Quỹ").get_full_name() == "Quỹ"
