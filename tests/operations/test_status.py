from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.planning.models import SchedulerHeartbeat
from tests.factories import UserFactory, grant_role

URL = "/system/"


@pytest.fixture
def status_dir(settings: Any, tmp_path: Path) -> Path:
    settings.BACKUP_STATUS_DIR = str(tmp_path)
    settings.APP_VERSION = "abc1234"
    return tmp_path


def write(folder: Path, file: str, at: datetime, **data: Any) -> None:
    (folder / file).write_text(json.dumps({"at": at.isoformat(), **data}), encoding="utf-8")


def good_backup(folder: Path, at: datetime, copy: str = "ok") -> None:
    data = {"name": "20261224-020000-daily", "size": 5 * 1024**2, "total": 100, "free": 50}
    write(folder, "success.json", at, copy=copy, **data)


def open_page(client: Client, admin: User) -> str:
    client.force_login(admin)
    response = client.get(URL)
    assert response.status_code == 200
    return response.content.decode()


@pytest.mark.parametrize("role", ["maintenance_manager", "asset_manager"])
def test_only_admin_sees_status(client: Client, roles: None, role: str) -> None:
    client.force_login(grant_role(UserFactory.create(), role))
    assert client.get(URL).status_code == 403


def test_healthy_system_shows_no_warning(client: Client, admin: User, status_dir: Path) -> None:
    SchedulerHeartbeat.objects.create(pk=1, beat_at=timezone.now())
    good_backup(status_dir, timezone.now())
    page = open_page(client, admin)
    assert 'role="alert"' not in page
    for text in ("abc1234", "20261224-020000-daily", "5,0", "Đã chép", "127.0.0.1"):
        assert text in page


def test_missing_backup_and_scheduler_are_reported(
    client: Client, admin: User, status_dir: Path
) -> None:
    page = open_page(client, admin)
    assert "Bộ định thời đã ngừng" in page
    assert "Chưa có bản sao lưu nào" in page


def test_old_backup_is_reported(client: Client, admin: User, status_dir: Path) -> None:
    good_backup(status_dir, timezone.now() - timedelta(hours=27))
    assert "Đã quá 26 giờ" in open_page(client, admin)


def test_failed_backup_is_reported_with_its_step(
    client: Client, admin: User, status_dir: Path
) -> None:
    good_backup(status_dir, timezone.now())
    write(status_dir, "failure.json", timezone.now(), step="xuất cơ sở dữ liệu")
    assert "ở bước xuất cơ sở dữ liệu" in open_page(client, admin)


@pytest.mark.parametrize(
    ("copy", "warning"),
    [("failed", "Chưa chép được bản sao lưu"), ("unset", "chỉ nằm trên máy chủ này")],
)
def test_missing_second_copy_is_reported(
    client: Client, admin: User, status_dir: Path, copy: str, warning: str
) -> None:
    good_backup(status_dir, timezone.now(), copy)
    assert warning in open_page(client, admin)


def test_broken_status_file_does_not_break_page(
    client: Client, admin: User, status_dir: Path
) -> None:
    (status_dir / "success.json").write_text("{dở dang", encoding="utf-8")
    assert "Chưa có bản sao lưu nào" in open_page(client, admin)
