from __future__ import annotations

import json

import pytest
from django.conf import settings

from apps.assets.models import AssetCategory, AssetStatus, ImportanceLevel
from apps.catalogs.models import MaintenanceType, WorkOrderStatus

SCREENS = settings.BASE_DIR / "plans/261223-0939-workflow-init/discovery/site/raw/screens.json"

pytestmark = pytest.mark.django_db
needs_legacy_data = pytest.mark.skipif(
    not SCREENS.exists(), reason="dữ liệu khảo sát site cũ không nằm trong kho"
)


def legacy_names(model: str) -> dict[int, str]:
    lookups = json.loads(SCREENS.read_text(encoding="utf-8"))["lookups"]
    return {row["id"]: row["name"] for row in lookups[model]}


@needs_legacy_data
@pytest.mark.fr("FR-031")
def test_status_codes_equal_legacy_ids() -> None:
    statuses = dict(WorkOrderStatus.objects.values_list("code", "name"))
    assert list(statuses) == [1, 2, 3, 4, *range(6, 17)]
    assert statuses == legacy_names("cmms.work.order.status")


@needs_legacy_data
def test_maintenance_types_equal_legacy_ids() -> None:
    types = dict(MaintenanceType.objects.values_list("code", "name"))
    assert types == legacy_names("cmms.maintenance.type")


@needs_legacy_data
@pytest.mark.fr("FR-016")
def test_asset_catalogs() -> None:
    statuses = dict(AssetStatus.objects.values_list("legacy_id", "name"))
    assert statuses == legacy_names("cmms.asset.status")
    assert list(ImportanceLevel.objects.values_list("name", flat=True)) == ["A", "B", "C"]


@pytest.mark.fr("FR-010")
def test_three_category_roots() -> None:
    assert list(AssetCategory.objects.values_list("sys_code", "depth")) == [(1, 1), (2, 1), (3, 1)]
    assert not any(AssetCategory.objects.find_problems())
