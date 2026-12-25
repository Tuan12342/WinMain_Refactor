"""SC-002: mọi bảng được ánh xạ đều nạp đủ dòng, nối đúng cha-con, và chạy lại không nhân đôi."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from apps.assets.models import Asset, AssetPartner, LocationHistory
from apps.legacy.source import Source
from apps.legacy.tables import TABLES
from apps.planning.models import RulePart
from apps.repair_requests.models import RepairRequestPart
from apps.workorders.models import DowntimeHistory, WorkOrder, WorkOrderTask

from . import exports
from .exports_full import full
from .test_import import load, reconcile

pytestmark = pytest.mark.django_db


def counts(folder: Path) -> dict[str, tuple[int, int]]:
    """Bảng cũ → (số dòng phải nạp, số dòng tìm thấy trong DB theo id cũ)."""
    source = Source(folder)
    found = {}
    for table in TABLES:
        ids = [pk + table.offset for pk in source.rows(table.legacy)]
        kept = table.target._base_manager.filter(legacy_id__in=ids)
        found[table.legacy] = (len(ids), kept.count())
    return found


def test_every_mapped_table_has_a_row() -> None:
    rows = full()
    assert [table.legacy for table in TABLES if not rows[table.legacy]] == []


def test_every_table_loads_reconciles_and_stays_put(tmp_path: Path) -> None:
    rows = full()
    folder = exports.write(tmp_path / "e", rows)
    load(folder)
    reconcile(folder)
    first = counts(folder)
    assert [name for name, (wanted, got) in first.items() if not wanted or wanted != got] == []
    load(folder)
    reconcile(folder)
    assert counts(folder) == first


def test_child_rows_point_at_their_parents(tmp_path: Path) -> None:
    load(exports.write(tmp_path / "e", full()))
    pump = Asset.objects.get(legacy_id=101)
    order = WorkOrder.objects.get(legacy_id=200)
    assert WorkOrderTask.objects.get().work_order == order
    assert DowntimeHistory.objects.get().work_order == order
    assert RepairRequestPart.objects.get().repair_request.legacy_id == 120
    assert AssetPartner.objects.get().asset == pump
    assert LocationHistory.objects.get().from_name == "Nhà máy"
    assert WorkOrder.objects.get(legacy_id=201).plan is not None
    # Ba bảng vật tư của luật cùng id cũ vẫn là ba dòng khác nhau.
    parts = RulePart.objects.all()
    assert sorted(part.quantity for part in parts) == [Decimal(1), Decimal(1), Decimal(5)]
    assert {
        (p.time_rule is not None, p.meter_rule is not None, p.event_rule is not None) for p in parts
    } == {(True, False, False), (False, True, False), (False, False, True)}
