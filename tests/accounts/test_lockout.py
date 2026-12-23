from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.db import connection
from django.test import Client
from django.utils import timezone

from apps.accounts.lockout import LoginLocked, reserve_attempt
from apps.accounts.models import LoginAttempt, User
from tests.factories import PASSWORD


def attempt(client: Client, username: str, password: str, ip: str = "10.0.0.1"):  # type: ignore[no-untyped-def]
    data = {"username": username, "password": password}
    return client.post("/accounts/login/", data, REMOTE_ADDR=ip)


def fail_five_times(client: Client, username: str) -> None:
    for _ in range(5):
        assert "không đúng" in attempt(client, username, "sai").content.decode()


def test_lockout_after_five_failures(client: Client, user: User) -> None:
    fail_five_times(client, user.username)
    response = attempt(client, user.username, PASSWORD)
    assert response.status_code == 200
    assert "Thử lại sau 15 phút" in response.content.decode()


def test_empty_submit_is_not_counted(client: Client, user: User) -> None:
    attempt(client, user.username, "")
    attempt(client, "", "sai")
    assert not LoginAttempt.objects.exists()


def test_lockout_ignores_username_case_and_spaces(client: Client, user: User) -> None:
    fail_five_times(client, user.username)
    response = attempt(client, f" {user.username.upper()} ", "sai")
    assert "quá nhiều lần" in response.content.decode()


def test_lockout_is_per_username_and_ip(client: Client, user: User) -> None:
    fail_five_times(client, "nguoi-khac")
    assert attempt(client, user.username, PASSWORD).status_code == 302

    client.logout()
    fail_five_times(client, user.username)
    assert attempt(client, user.username, PASSWORD, ip="10.0.0.2").status_code == 302


def test_lockout_message_shows_remaining_time(client: Client, user: User) -> None:
    fail_five_times(client, user.username)
    LoginAttempt.objects.update(attempted_at=timezone.now() - timedelta(minutes=14, seconds=30))
    assert "Thử lại sau 1 phút" in attempt(client, user.username, PASSWORD).content.decode()


def test_server_error_is_not_counted_as_wrong_password(client: Client, user: User) -> None:
    client.raise_request_exception = False
    with patch("django.contrib.auth.forms.authenticate", side_effect=RuntimeError):
        assert attempt(client, user.username, PASSWORD).status_code == 500
    assert not LoginAttempt.objects.exists()


def test_lockout_expires_and_old_rows_are_removed(client: Client, user: User) -> None:
    fail_five_times(client, user.username)
    LoginAttempt.objects.update(attempted_at=timezone.now() - timedelta(minutes=15, seconds=1))
    assert attempt(client, user.username, PASSWORD).status_code == 302
    assert not LoginAttempt.objects.exists()


def test_attempts_while_locked_do_not_extend_lockout(client: Client, user: User) -> None:
    fail_five_times(client, user.username)
    attempt(client, user.username, "sai")
    assert LoginAttempt.objects.count() == 5


def test_successful_login_resets_counter(client: Client, user: User) -> None:
    for _ in range(4):
        attempt(client, user.username, "sai")
    assert attempt(client, user.username, PASSWORD).status_code == 302
    assert not LoginAttempt.objects.exists()


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_concurrent_attempts_cannot_exceed_limit() -> None:
    def reserve(_: int) -> bool:
        try:
            reserve_attempt("nhanvien", "10.0.0.1")
        except LoginLocked:
            return False
        else:
            return True
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(reserve, range(12)))
    assert results.count(True) == 5
