"""Nạp file xuất vào DB."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from apps.accounts.models import Employee, User
from apps.assets.models import Asset, AssetCategory, Project
from apps.core.models import ChangeLog, Comment, Follower, GeneralSetting
from apps.meters.models import Meter, MeterReading
from apps.planning.models import MeterRule, TimeRule
from apps.planning.scheduler import run_all
from apps.workorders.models import WorkOrder
from apps.workorders.services import create_work_order
from apps.workorders.statuses import Status
from tests.factories import make_asset, make_work_order

from . import exports

pytestmark = pytest.mark.django_db


def load(folder: Path, *options: str) -> str:
    out = StringIO()
    call_command("import_legacy", str(folder), "--again", *options, stdout=out)
    return out.getvalue()


def reconcile(folder: Path) -> str:
    out = StringIO()
    call_command("reconcile_legacy", str(folder), stdout=out)
    return out.getvalue()


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return exports.write(tmp_path / "export", exports.basic())


def test_clean_export_loads_and_reconciles(folder: Path) -> None:
    load(folder)
    reconcile(folder)
    pump = Asset.objects.get(legacy_id=101)
    assert pump.full_name == "Nhà máy / Bơm 1"
    assert Asset.objects.get_parent(pump) == Asset.objects.get(legacy_id=100)
    assert Project.objects.get(legacy_id=6).site.legacy_id == 5
    assert Employee.objects.get(legacy_id=51).manager == Employee.objects.get(legacy_id=50)
    assert WorkOrder.objects.get(legacy_id=200).repair_request is not None


def test_import_reuses_seeded_category_roots(folder: Path) -> None:
    before = set(AssetCategory.objects.filter(depth=1).values_list("pk", "name"))
    load(folder)
    assert set(AssetCategory.objects.filter(depth=1).values_list("pk", "name")) == before
    assert AssetCategory.objects.get_parent(AssetCategory.objects.get(legacy_id=60)).legacy_id == 2


def test_import_keeps_legacy_timestamps(folder: Path) -> None:
    load(folder)
    order = WorkOrder.objects.get(legacy_id=200)
    assert order.created_at == datetime(2024, 5, 6, 7, 8, 9, tzinfo=UTC)
    assert order.updated_at == datetime(2025, 3, 1, 2, tzinfo=UTC)
    assert order.created_by == User.objects.get(username="an.tv")


def test_import_keeps_status_nine(folder: Path) -> None:
    load(folder)
    assert WorkOrder.objects.get(legacy_id=200).status.legacy_id == 9


def test_import_marks_open_orders_as_backlog(folder: Path) -> None:
    load(folder)
    # Phiếu 200 chờ đóng, phiếu 201 đã hoàn thành.
    assert dict(WorkOrder.objects.values_list("legacy_id", "is_backlog")) == {200: True, 201: False}
    load(folder)
    reconcile(folder)
    assert WorkOrder.objects.filter(is_backlog=True).count() == 1


@pytest.mark.parametrize("last", ["WO2605151", "WO2607000"])
def test_next_code_is_above_every_old_code(tmp_path: Path, last: str) -> None:
    rows = exports.basic()
    exports.order(rows, 202, last if last != "WO2605151" else "WO2500001")
    load(exports.write(tmp_path / "e", rows))
    asset = Asset.objects.get(legacy_id=101)
    order = create_work_order(asset=asset, name="Mới", status=Status.OPEN, by=None)
    assert int(order.code[-5:]) == int(last[-5:]) + 1


def test_import_twice_keeps_users_and_chatter_counts(folder: Path) -> None:
    load(folder)
    user = User.objects.get(username="an.tv")
    user.set_password("mat-khau-tam-1")
    user.must_change_password = False
    user.save()
    models: list[Any] = [
        User, Comment, ChangeLog, Follower, Asset, WorkOrder, MeterReading, Employee, Meter,
    ]  # fmt: skip
    counts = [model.objects.count() for model in models]
    load(folder)
    reconcile(folder)
    assert [model.objects.count() for model in models] == counts
    user.refresh_from_db()
    assert user.check_password("mat-khau-tam-1")
    assert not user.must_change_password


def test_second_import_updates_changed_rows(tmp_path: Path) -> None:
    rows = exports.basic()
    load(exports.write(tmp_path / "e", rows))
    rows["cmms.asset"][1] |= {"name": "Bơm 1A", "parent_id": False}
    load(exports.write(tmp_path / "e", rows))
    reconcile(tmp_path / "e")
    pump = Asset.objects.get(legacy_id=101)
    assert (pump.full_name, pump.depth) == ("Bơm 1A", 1)


def test_new_users_need_a_password_from_admin(folder: Path) -> None:
    load(folder)
    user = User.objects.get(username="an.tv")
    assert (user.last_name, user.first_name) == ("Trần Văn", "An")
    assert not user.has_usable_password()
    assert user.must_change_password
    # Thang bảo trì lấy vai trò cao nhất; thang tài sản tính riêng.
    names = set(user.groups.values_list("name", flat=True))
    assert names == {"Bảo trì / Quản lý", "Tài sản / Quản lý"}


def test_import_does_not_trigger_rules(folder: Path) -> None:
    load(folder)
    assert WorkOrder.objects.count() == 2
    assert not GeneralSetting.objects.get().generation_enabled
    run_all(timezone.now())
    assert WorkOrder.objects.count() == 2


def test_rules_remember_what_the_old_site_generated(folder: Path) -> None:
    load(folder)
    time_rule = TimeRule.objects.get(legacy_id=111)
    assert time_rule.next_due == datetime(2025, 3, 1, 1, tzinfo=UTC)
    assert time_rule.last_scheduled_for == datetime(2025, 2, 1, 1, tzinfo=UTC)
    assert time_rule.completion_days is None
    meter_rule = MeterRule.objects.get(legacy_id=112)
    assert (meter_rule.next_value, meter_rule.counted_from) == (Decimal(200), Decimal(100))
    assert meter_rule.active


def test_import_refuses_when_native_work_orders_exist(folder: Path) -> None:
    make_work_order(make_asset("Tự nhập"))
    with pytest.raises(CommandError, match="phiếu công việc"):
        load(folder)
    assert not WorkOrder.objects.filter(legacy_id__isnull=False).exists()


def test_import_refuses_an_unfinished_export(folder: Path) -> None:
    path = folder / "manifest.json"
    path.write_text(path.read_text().replace("finished_at", "x"), encoding="utf-8")
    with pytest.raises(CommandError, match="chưa xong"):
        load(folder)


def test_dry_run_writes_nothing(folder: Path) -> None:
    users = User.objects.count()
    assert "Chạy thử" in load(folder, "--dry-run")
    assert User.objects.count() == users
    assert not Asset.objects.exists()
    assert (folder / "import-issues.csv").exists()


def test_messages_become_comments_and_history(folder: Path) -> None:
    load(folder)
    comment = Comment.objects.get(legacy_id=300)
    assert comment.body == "Đã xem & ghi nhận"
    assert comment.author.username == "an.tv"
    logs = ChangeLog.objects.filter(legacy_id=301)
    # `redact_log` nhận ra trường tài sản theo tên trường.
    assert set(logs.values_list("field", "label", "old_value", "new_value")) == {
        ("legacy", "Tình trạng", "Mới", "Mở"),
        ("asset", "Tài Sản", "A", "B"),
    }
    assert Follower.objects.count() == 1


def test_order_creator_is_the_one_the_old_site_showed(tmp_path: Path) -> None:
    rows = exports.basic()
    rows["res.users"].append(exports.row("res.users", 41, login="binh", name="Lê Bình"))
    rows["cmms.work.order"][0]["create_user_id"] = exports.ref(41)
    load(exports.write(tmp_path / "e", rows))
    creators = WorkOrder.objects.order_by("legacy_id").values_list(
        "created_by__username", flat=True
    )
    assert list(creators) == ["binh", "an.tv"]
