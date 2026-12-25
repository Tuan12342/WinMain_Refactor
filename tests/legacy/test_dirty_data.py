"""Dữ liệu bẩn của site cũ: vẫn nạp, có lý do trong danh sách cần xem, và đối chiếu vẫn khớp."""

from __future__ import annotations

import csv
from io import BytesIO
from pathlib import Path

import pytest
from django.core.management.base import CommandError
from PIL import Image

from apps.assets.models import Asset, AssetImage
from apps.catalogs.models import Part
from apps.core.models import Attachment, ChangeLog
from apps.meters.models import Meter
from apps.planning.models import MeterRule, TimeRule
from apps.workorders.models import WorkOrder
from tests.legacy import exports
from tests.legacy.exports import ref
from tests.legacy.test_import import load, reconcile

pytestmark = pytest.mark.django_db


def kinds(folder: Path) -> set[str]:
    with (folder / "import-issues.csv").open(encoding="utf-8-sig", newline="") as file:
        return {row["kind"] for row in csv.DictReader(file)}


def run(folder: Path, rows: exports.Rows, *files: tuple[str, int, bytes]) -> set[str]:
    exports.write(folder, rows, files)
    load(folder)
    reconcile(folder)
    return kinds(folder)


def test_blank_and_repeated_codes(tmp_path: Path) -> None:
    rows = exports.basic()
    exports.order(rows, 202, False)
    exports.order(rows, 203, "WO2605151")
    found = run(tmp_path / "e", rows)
    assert {"Mã phiếu trống", "Mã phiếu trùng"} <= found
    assert WorkOrder.objects.get(legacy_id=202).code == "LEGACY-202"
    assert WorkOrder.objects.get(legacy_id=203).code == "WO2605151-2"


def test_end_before_start_is_kept_in_history(tmp_path: Path) -> None:
    rows = exports.basic()
    exports.order(rows, 202, "WO2600002", date_start="2025-02-02 00:00:00",
                  date_completed="2025-02-01 00:00:00", progress_rate=140.0)  # fmt: skip
    assert {"Kết thúc trước bắt đầu", "Tiến độ ngoài 0–100"} <= run(tmp_path / "e", rows)
    order = WorkOrder.objects.get(legacy_id=202)
    assert order.actual_end is None
    assert order.progress == 100
    assert ChangeLog.objects.get(field="legacy_import").old_value == "01-02-2025 07:00"


def test_unreadable_parent_goes_under_the_unknown_place(tmp_path: Path) -> None:
    rows = exports.basic()
    category = ref(60)
    rows["cmms.asset"] += [
        exports.row("cmms.asset", 102, name="Mồ côi", parent_id=ref(999), categ_id=category),
        exports.row("cmms.asset", 103, name="Vòng A", parent_id=ref(104), categ_id=category),
        exports.row("cmms.asset", 104, name="Vòng B", parent_id=ref(103), categ_id=category),
    ]
    assert "Cha con trỏ vòng" in run(tmp_path / "e", rows)
    orphan = Asset.objects.get(legacy_id=102)
    assert orphan.full_name == "Chưa xác định vị trí / Mồ côi"
    assert Asset.objects.find_problems() == ([], [], [], [], [])
    load(tmp_path / "e")
    reconcile(tmp_path / "e")


def test_required_records_the_old_site_hides(tmp_path: Path) -> None:
    rows = exports.basic()
    rows["cmms.wo.part.line"].append(
        exports.row("cmms.wo.part.line", 212, work_order_id=ref(200), product_id=ref(999, "Phớt"))
    )
    exports.order(rows, 202, "WO2600002", main_asset_id=False, error_type_id=ref(999))
    assert "Liên kết không đọc được" in run(tmp_path / "e", rows)
    part = Part.objects.get(legacy_id=999)
    assert (part.name, part.active) == ("Phớt", False)
    assert WorkOrder.objects.get(legacy_id=202).asset.name == "Chưa xác định vị trí"


def test_test_records_are_left_out(tmp_path: Path) -> None:
    rows = exports.basic()
    exports.order(rows, 22109, "WO2609999")
    exports.message(rows, 302, "comment", "thử", res_id=22109)
    run(tmp_path / "e", rows)
    assert not WorkOrder.objects.filter(legacy_id=22109).exists()


def test_rules_that_cannot_run_are_turned_off(tmp_path: Path) -> None:
    rows = exports.basic()
    rule = rows["cmms.schedule.meter.reading"][0]
    rows["cmms.schedule.meter.reading"] += [
        rule | {"id": 114, "frequency": 0.0},
        rule | {"id": 115, "every_unit_id": False},
    ]
    rows["cmms.schedule.trigger"].append(
        rows["cmms.schedule.trigger"][0] | {"id": 116, "frequency": 0}
    )
    assert "Luật thông số phải tắt" in run(tmp_path / "e", rows)
    assert not MeterRule.objects.filter(legacy_id__in=[114, 115], active=True).exists()
    assert not TimeRule.objects.get(legacy_id=116).active
    assert Meter.objects.filter(legacy_id=None, enabled=False).count() == 1


def test_two_meters_with_one_unit_are_told_apart_by_name(tmp_path: Path) -> None:
    rows = exports.basic()
    meter = rows["cmms.meter.reading"][0]
    rows["cmms.meter.reading"].append(meter | {"id": 92, "description": "Giờ chạy phụ"})
    rule = rows["cmms.schedule.meter.reading"][0]
    rows["cmms.schedule.meter.reading"].append(rule | {"id": 114, "name": "Thay dầu Giờ chạy phụ"})
    run(tmp_path / "e", rows)
    assert MeterRule.objects.get(legacy_id=114).meter.legacy_id == 92
    assert not MeterRule.objects.get(legacy_id=112).active


def test_two_orders_for_one_period_keep_the_plan(tmp_path: Path) -> None:
    rows = exports.basic()
    exports.order(rows, 202, "WO2600002", schedule_id=ref(110), schedule_trigger_id=ref(111),
                  sugested_start_date="2025-02-01 01:00:00")  # fmt: skip
    assert "Hai phiếu cùng luật cùng hạn" in run(tmp_path / "e", rows)
    order = WorkOrder.objects.get(legacy_id=202)
    assert order.time_rule is None
    assert order.plan is not None


def png() -> bytes:
    output = BytesIO()
    Image.new("RGB", (8, 8)).save(output, "PNG")
    return output.getvalue()


def test_files_get_a_suffix_and_bad_ones_are_listed(tmp_path: Path) -> None:
    rows = exports.basic()
    rows["cmms.document"] = [
        exports.row("cmms.document", 400, name="Hướng dẫn"),
        exports.row("cmms.document", 401, name="setup.exe"),
    ]
    rows["cmms.asset"][1]["asset_document"] = [400, 401]
    files = [
        ("cmms.document.file_document", 400, b"%PDF-1.4 x"),
        ("cmms.document.file_document", 401, b"MZ\x90\x00"),
        ("cmms.asset.image", 101, png()),
        ("cmms.asset.image2", 101, b"khong phai anh"),
    ]
    assert "File không nhận được" in run(tmp_path / "e", rows, *files)
    assert Attachment.objects.get().name == "Hướng dẫn.pdf"
    assert AssetImage.objects.get().slot == 1
    load(tmp_path / "e")
    assert (Attachment.objects.count(), AssetImage.objects.count()) == (1, 1)


def test_dry_run_leaves_no_files(tmp_path: Path, settings: object) -> None:
    files = [("cmms.asset.image", 101, png())]
    load(exports.write(tmp_path / "e", exports.basic(), files), "--dry-run")
    media = [path for path in tmp_path.rglob("*") if path.is_file()]
    assert all((tmp_path / "e") in path.parents for path in media)


def test_reconcile_catches_a_changed_value(tmp_path: Path) -> None:
    folder = exports.write(tmp_path / "e", exports.basic())
    load(folder)
    Asset.objects.filter(legacy_id=101).update(serial="khác")
    WorkOrder.objects.filter(legacy_id=201).delete()
    with pytest.raises(CommandError, match="lệch"):
        reconcile(folder)
    report = (folder / "reconcile-report.md").read_text(encoding="utf-8")
    assert "101: serial" in report
    assert "201: thiếu" in report
