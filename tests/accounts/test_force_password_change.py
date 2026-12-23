from __future__ import annotations

import pytest
from django.test import Client

from apps.accounts.models import User
from tests.factories import PASSWORD
from tests.urls import all_view_names, sample_url

from .test_login import PUBLIC_VIEWS

CHANGE = "/accounts/password/"
NEW_PASSWORD = "Xi-Mang-Moi-77"
ALLOWED = PUBLIC_VIEWS | {"accounts:password_change"}


def change_password(client: Client, old: str, new: str, repeat: str | None = None):  # type: ignore[no-untyped-def]
    data = {"old_password": old, "new_password1": new, "new_password2": repeat or new}
    return client.post(CHANGE, data)


@pytest.mark.parametrize("view_name", [n for n in all_view_names() if n not in ALLOWED])
def test_must_change_password_blocks_all_pages(
    client: Client, new_user: User, view_name: str
) -> None:
    client.force_login(new_user)
    response = client.get(sample_url(view_name))
    assert response.status_code == 302
    assert response["Location"] == CHANGE


def test_htmx_request_gets_hx_redirect_to_password_change(client: Client, new_user: User) -> None:
    client.force_login(new_user)
    response = client.get("/", headers={"HX-Request": "true"})
    assert response.status_code == 200
    assert response["HX-Redirect"] == CHANGE


def test_blocked_user_can_open_change_page_and_log_out(client: Client, new_user: User) -> None:
    client.force_login(new_user)
    assert client.get(CHANGE).status_code == 200
    assert client.post("/accounts/logout/")["Location"] == "/accounts/login/"


def test_changing_password_unblocks_and_keeps_session(client: Client, new_user: User) -> None:
    client.force_login(new_user)
    response = change_password(client, PASSWORD, NEW_PASSWORD)
    assert response["Location"] == "/"
    page = client.get("/")
    assert page.status_code == 200
    assert "Đã đổi mật khẩu." in page.content.decode()

    new_user.refresh_from_db()
    assert not new_user.must_change_password
    assert new_user.check_password(NEW_PASSWORD)


def test_changing_password_ends_other_sessions(client: Client, new_user: User) -> None:
    other = Client()
    other.force_login(new_user)
    client.force_login(new_user)
    change_password(client, PASSWORD, NEW_PASSWORD)
    assert other.get("/")["Location"].startswith("/accounts/login/")


@pytest.mark.parametrize(
    ("old", "new", "repeat"),
    [
        pytest.param(PASSWORD, PASSWORD, PASSWORD, id="trung-mat-khau-cu"),
        pytest.param("sai", NEW_PASSWORD, NEW_PASSWORD, id="sai-mat-khau-cu"),
        pytest.param(PASSWORD, NEW_PASSWORD, "khac", id="nhap-lai-khong-khop"),
        pytest.param(PASSWORD, "12345678", "12345678", id="qua-yeu"),
    ],
)
def test_rejected_change_keeps_user_blocked(
    client: Client, new_user: User, old: str, new: str, repeat: str
) -> None:
    client.force_login(new_user)
    assert change_password(client, old, new, repeat).status_code == 200
    new_user.refresh_from_db()
    assert new_user.must_change_password
    assert new_user.check_password(PASSWORD)


@pytest.mark.django_db
def test_flag_defaults() -> None:
    assert User.objects.create_user("a", password=PASSWORD).must_change_password
    assert not User.objects.create_superuser("b", password=PASSWORD).must_change_password
