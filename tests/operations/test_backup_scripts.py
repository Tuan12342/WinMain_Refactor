"""Phần của script sao lưu kiểm được không cần Docker. Cả vòng thì chạy scripts/restore-test.sh."""

from __future__ import annotations

import os
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest
from django.apps import apps
from django.db import connection, models

SCRIPTS = Path(__file__).resolve().parents[2] / "docker" / "backup"


def prune(folder: Path) -> set[str]:
    subprocess.run(["bash", str(SCRIPTS / "prune.sh"), str(folder)], check=True)  # noqa: S603, S607
    return {item.name for item in folder.iterdir()}


def make_sets(folder: Path, last: date, days: int, label: str = "daily") -> list[str]:
    """Mỗi ngày một bản, mới nhất đứng đầu."""
    names = [f"{last - timedelta(days=back):%Y%m%d}-020000-{label}" for back in range(days)]
    for name in names:
        (folder / name).mkdir()
        (folder / name / "db.dump").touch()
    return names


def test_keeps_14_daily_and_last_of_8_weeks(tmp_path: Path) -> None:
    # 2026-12-20 là Chủ nhật, nên 14 bản ngày là đúng hai tuần cuối.
    names = make_sets(tmp_path, date(2026, 12, 20), 100)
    sundays = names[14:70:7]
    assert prune(tmp_path) == set(names[:14]) | set(sundays)


def test_pruning_every_day_still_reaches_8_weeks_back(tmp_path: Path) -> None:
    """Dọn mỗi ngày không được xoá mất bản mà tuần sau mới cần giữ."""
    first = date(2026, 8, 1)
    for number in range(120):
        make_sets(tmp_path, first + timedelta(days=number), 1)
        kept = prune(tmp_path)
    assert len(kept) == 14 + 8


def test_other_kinds_do_not_use_up_daily_places(tmp_path: Path) -> None:
    daily = make_sets(tmp_path, date(2026, 12, 20), 14)
    deploys = make_sets(tmp_path, date(2026, 12, 20), 7, "deploy")
    assert prune(tmp_path) == set(daily) | set(deploys[:5])


def test_unknown_folders_are_left_alone(tmp_path: Path) -> None:
    (tmp_path / "tai-lieu").mkdir()
    (tmp_path / ".cmms-backup-target").touch()
    assert prune(tmp_path) == {"tai-lieu", ".cmms-backup-target"}


def make_real_set(folder: Path, name: str) -> None:
    (folder / name).mkdir()
    (folder / name / "db.dump").write_bytes(name.encode())
    subprocess.run(  # noqa: S602
        "sha256sum db.dump > SHA256SUMS",  # noqa: S607
        shell=True,
        check=True,
        cwd=folder / name,
    )


def copy(source: Path, target: Path) -> int:
    command = ["bash", str(SCRIPTS / "copy.sh"), str(source), str(target)]
    return subprocess.run(command, check=False).returncode  # noqa: S603


@pytest.fixture
def places(tmp_path: Path) -> tuple[Path, Path]:
    source, target = tmp_path / "backups", tmp_path / "copy"
    source.mkdir()
    target.mkdir()
    return source, target


def test_copy_refuses_unmarked_target(places: tuple[Path, Path]) -> None:
    """Ổ mạng chưa gắn: chép vào đĩa máy chủ thì tưởng có hai bản mà chỉ có một."""
    source, target = places
    make_real_set(source, "20261220-020000-daily")
    assert copy(source, target) == 1
    assert list(target.iterdir()) == []


def test_copy_catches_up_and_is_repeatable(places: tuple[Path, Path]) -> None:
    source, target = places
    (target / ".cmms-backup-target").touch()
    names = ["20261219-020000-daily", "20261220-020000-daily"]
    for name in names:
        make_real_set(source, name)
    (target / ".partial-20261219-020000-daily").mkdir()
    assert copy(source, target) == 0
    assert copy(source, target) == 0
    assert {item.name for item in target.iterdir()} == {".cmms-backup-target", *names}


def test_one_broken_set_does_not_stop_the_others(places: tuple[Path, Path]) -> None:
    source, target = places
    (target / ".cmms-backup-target").touch()
    (source / "2025-tai-lieu").mkdir()
    for name in ("20261218-020000-daily", "20261219-020000-daily", "20261220-020000-daily"):
        make_real_set(source, name)
    (source / "20261219-020000-daily" / "db.dump").write_bytes(b"hong")
    assert copy(source, target) == 1
    assert {item.name for item in target.iterdir()} == {
        ".cmms-backup-target",
        "20261218-020000-daily",
        "20261220-020000-daily",
    }


@pytest.mark.parametrize("moment", ["2:00", "24:00", "02:60", ""])
def test_wrong_backup_time_is_refused(moment: str) -> None:
    result = subprocess.run(  # noqa: S603
        ["bash", str(SCRIPTS / "loop.sh")],  # noqa: S607
        env={**os.environ, "BACKUP_AT": moment},
        check=False,
        timeout=10,
    )
    assert result.returncode == 1


def test_restore_test_checks_every_file_column(db: None) -> None:
    sql = (SCRIPTS / "referenced-files.sql").read_text(encoding="utf-8")
    for model in apps.get_models():
        for field in model._meta.concrete_fields:
            if isinstance(field, models.FileField):
                expected = f"{field.column} FROM {model._meta.db_table} "
                assert expected in sql
    with connection.cursor() as cursor:
        cursor.execute(sql)
