from __future__ import annotations

from typing import Any

import pytest
from django.http import HttpRequest, HttpResponse
from django.test import Client, RequestFactory

from apps.accounts.models import User
from apps.operations.logs import current_request_id
from apps.operations.middleware import RealIpMiddleware, RequestIdMiddleware
from tests.factories import PASSWORD


@pytest.fixture
def behind_nginx(settings: Any) -> None:
    """Như compose.prod.yaml: BEHIND_PROXY bật."""
    settings.MIDDLEWARE = ["apps.operations.middleware.RealIpMiddleware", *settings.MIDDLEWARE]


def log_in(client: Client, username: str, password: str, real_ip: str) -> Any:
    data = {"username": username, "password": password}
    return client.post(
        "/accounts/login/", data, headers={"X-Real-IP": real_ip}, REMOTE_ADDR="172.18.0.5"
    )


@pytest.mark.usefixtures("behind_nginx")
def test_two_people_behind_nginx_do_not_lock_each_other(client: Client, user: User) -> None:
    for _ in range(5):
        log_in(client, user.username, "sai", "192.168.1.20")
    assert (
        "quá nhiều lần" in log_in(client, user.username, PASSWORD, "192.168.1.20").content.decode()
    )
    assert log_in(client, user.username, PASSWORD, "192.168.1.30").status_code == 302


def test_real_ip_header_is_ignored_without_proxy(client: Client, user: User) -> None:
    """Không có nginx thì ai cũng tự khai được header này để né khoá."""
    for number in range(5):
        log_in(client, user.username, "sai", f"192.168.1.{number}")
    assert (
        "quá nhiều lần" in log_in(client, user.username, PASSWORD, "192.168.1.99").content.decode()
    )


def test_direct_healthcheck_keeps_its_own_address() -> None:
    seen: list[str] = []

    def view(request: HttpRequest) -> HttpResponse:
        seen.append(request.META["REMOTE_ADDR"])
        return HttpResponse()

    RealIpMiddleware(view)(RequestFactory().get("/healthz"))
    assert seen == ["127.0.0.1"]


@pytest.mark.parametrize(
    ("given", "kept"),
    [("a" * 32, True), ("", False), ("abc", False), ("a" * 32 + "\nERROR giả", False)],
)
def test_request_id_comes_from_nginx_or_is_generated(given: str, kept: bool) -> None:
    request = RequestFactory().get("/", headers={"X-Request-ID": given})
    response = RequestIdMiddleware(lambda _: HttpResponse())(request)
    assert (response["X-Request-ID"] == given) is kept
    assert len(response["X-Request-ID"]) == 32
    assert current_request_id.get() == response["X-Request-ID"]
