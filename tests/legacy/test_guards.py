"""Những lúc phải từ chối nạp, và những gì báo cáo phải nói ra."""

from __future__ import annotations

from io import StringIO
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

import apps.legacy as package
from apps.accounts.models import User
from apps.assets.models import AssetEvent
from apps.core.chatter.services import log_event
from apps.core.models import ChangeLog, GeneralSetting
from apps.legacy.dropped import DROPPED, IGNORED
from apps.legacy.tables import TABLES
from apps.meters.models import Meter
from apps.planning.models import MeterRule
from apps.workorders.models import DowntimeHistory, WorkOrder
from scripts.legacy_export.tables import TABLES as EXPORTED

from . import exports, exports_full
from .exports import ref
from .test_dirty_data import kinds, png
from .test_import import load, reconcile

pytestmark = pytest.mark.django_db


def test_import_refuses_after_users_have_worked(tmp_path: Path) -> None:
    folder = exports.write(tmp_path / "e", exports.basic())
    load(folder)
    order = WorkOrder.objects.get(legacy_id=200)
    log_event(order, "status", "Tình trạng", "a", "b", User.objects.get(username="an.tv"))
    with pytest.raises(CommandError, match="ghi đè"):
        load(folder)


def test_second_import_must_be_asked_for(tmp_path: Path) -> None:
    folder = exports.write(tmp_path / "e", exports.basic())
    call_command("import_legacy", str(folder), stdout=StringIO())
    User.objects.filter(username="an.tv").update(is_active=False)
    with pytest.raises(CommandError, match="DB trống"):
        call_command("import_legacy", str(folder), stdout=StringIO())
    assert not User.objects.get(username="an.tv").is_active


def test_import_refuses_when_the_export_lost_records(tmp_path: Path) -> None:
    rows = exports.basic()
    load(exports.write(tmp_path / "e", rows))
    rows["cmms.work.order"].pop()
    with pytest.raises(CommandError, match="201"):
        load(exports.write(tmp_path / "e", rows))


def test_import_refuses_a_trial_export(tmp_path: Path) -> None:
    folder = exports.write(tmp_path / "e", exports.basic())
    path = folder / "manifest.json"
    text = path.read_text(encoding="utf-8").replace('"trial": false', '"trial": true')
    path.write_text(text, encoding="utf-8")
    with pytest.raises(CommandError, match="xuất thử"):
        load(folder)
    load(folder, "--allow-trial")


def test_files_lost_while_copying_are_noticed(tmp_path: Path) -> None:
    folder = exports.write(tmp_path / "e", exports.basic(), [("cmms.asset.image", 101, png())])
    (folder / "files" / "cmms.asset.image" / "101").unlink()
    with pytest.raises(CommandError, match=r"cmms\.asset\.image"):
        load(folder)


def test_every_exported_column_is_used_or_declared_dropped() -> None:
    folder = Path(package.__file__).parent
    code = "\n".join(
        path.read_text(encoding="utf-8")
        for path in folder.glob("*.py")
        if path.name != "dropped.py" and not path.name.startswith("tables")
    )
    mapped = {
        table.legacy: {
            column.source
            for columns in (table.columns, table.links, table.late)
            for column in columns.values()
        }
        for table in TABLES
    }
    lost = [
        f"{model}.{column}"
        for model, columns in EXPORTED.items()
        for column in columns
        if column not in mapped.get(model, set())
        and column not in DROPPED.get(model, {})
        and column not in IGNORED.get(model, set())
        and f'"{column}"' not in code
    ]
    assert lost == []


def test_report_names_what_was_not_imported(tmp_path: Path) -> None:
    rows = exports.basic()
    rows["cmms.meter.reading"][0]["notes"] = "ghi chú riêng"
    rows["cmms.scheduled.maintenance"][0]["maintenance_type"] = ref(2)
    rows["cmms.document"] = [exports.row("cmms.document", 400, name="Lẻ")]
    rows["cmms.asset"][1]["supplier"] = ref(999)
    folder = exports.write(tmp_path / "e", rows)
    load(folder)
    reconcile(folder)
    report = (folder / "reconcile-report.md").read_text(encoding="utf-8")
    assert "| cmms.meter.reading.notes | 1 |" in report
    assert "| cmms.scheduled.maintenance.maintenance_type | 1 |" in report
    assert "| cmms.document | 1 |" in report
    assert "| cmms.asset.supplier → supplier | 1 | 0 (lệch -1) |" in report
    assert "ghi chú riêng" not in report


def test_downtime_rows_the_new_site_cannot_hold(tmp_path: Path) -> None:
    rows = exports_full.full()
    first = rows["cmms.downtime.history"][0]
    first |= {"downtime_from": "2025-01-02 00:00:00", "downtime_to": "2025-01-01 00:00:00"}
    rows["cmms.downtime.history"].append(first | {"id": 2})
    folder = exports.write(tmp_path / "e", rows)
    load(folder)
    reconcile(folder)
    kept = DowntimeHistory.objects.get()
    assert (kept.legacy_id, kept.downtime_to) == (2, kept.downtime_from)
    assert ChangeLog.objects.filter(field="legacy_import").count() == 1


def test_missing_required_dates_fall_back_to_the_creation_date(tmp_path: Path) -> None:
    rows = exports_full.full()
    rows["cmms.downtime.history"][0]["downtime_to"] = False
    rows["cmms.unusual.breakdown"][0]["arising_date"] = False
    rows["cmms.asset.event"][0]["date_submitted"] = False
    rows["cmms.meter.reading.history"][0]["date_read"] = False
    folder = exports.write(tmp_path / "e", rows)
    load(folder)
    reconcile(folder)
    assert "Thiếu ngày bắt buộc" in kinds(folder)
    event = AssetEvent.objects.filter(legacy_id=rows["cmms.asset.event"][0]["id"]).get()
    assert event.occurred_at == event.created_at


def test_meter_rule_above_zero_is_turned_off(tmp_path: Path) -> None:
    rows = exports.basic()
    rule = rows["cmms.schedule.meter.reading"][0]
    rule |= {"type_every": False, "type_when": True, "when_unit_id": ref(7), "mile_stone": 0.0}
    load(exports.write(tmp_path / "e", rows))
    assert not MeterRule.objects.get(legacy_id=112).active


def test_meter_never_read_has_no_value(tmp_path: Path) -> None:
    rows = exports.basic()
    rows["cmms.meter.reading"][0] |= {"last_reading": 0.0, "date_submitted": False}
    load(exports.write(tmp_path / "e", rows))
    assert Meter.objects.get(legacy_id=90).last_value is None


def test_dry_run_forecasts_while_the_switch_is_off(tmp_path: Path) -> None:
    load(exports.write(tmp_path / "e", exports.basic()))
    assert not GeneralSetting.objects.get().generation_enabled
    out = StringIO()
    call_command("run_scheduler", "--once", "--dry-run", stdout=out)
    text = out.getvalue()
    assert "1 phiếu sắp sinh, 1 luật thông số đang bật" in text
    assert "đang TẮT" in text
    assert WorkOrder.objects.count() == 2
