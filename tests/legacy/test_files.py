"""Ảnh phiếu, hình kế hoạch, `ir.attachment`; file đã ghi phải bị xoá khi nạp hỏng."""

from __future__ import annotations

from pathlib import Path

import pytest

from apps.assets.models import Asset
from apps.core.models import Attachment
from apps.workorders.models import WorkOrder

from . import exports
from .test_dirty_data import png
from .test_import import load, reconcile

pytestmark = pytest.mark.django_db

PDF = b"%PDF-1.4 x"
Files = list[tuple[str, int, bytes]]


def rows_with_files() -> tuple[exports.Rows, Files]:
    rows = exports.basic()
    rows["cmms.document"] = [exports.row("cmms.document", 400, name="Sơ đồ")]
    rows["cmms.asset"][1]["asset_document"] = [400]
    rows["cmms.work.order"][0]["document_ids"] = [400]
    rows["cmms.schedule.trigger"][0]["rule_document_ids"] = [400]
    rows["ir.attachment"] = [
        exports.row("ir.attachment", 400, name="bien-ban.pdf", res_model="cmms.work.order",
                    res_id=200),
    ]  # fmt: skip
    files = [
        ("cmms.document.file_document", 400, PDF),
        ("ir.attachment.datas", 400, PDF + b"yz"),
        ("cmms.work.order.image", 200, png()),
        ("cmms.scheduled.maintenance.schedule_image", 110, png()),
        ("cmms.asset.image", 101, png()),
    ]
    return rows, files


def stored(tmp_path: Path) -> list[Path]:
    """File nằm ngoài thư mục xuất, tức do lệnh nạp ghi ra."""
    export = tmp_path / "e"
    return [p for p in tmp_path.rglob("*") if p.is_file() and export not in p.parents]


def test_every_kind_of_file_loads_once(tmp_path: Path) -> None:
    rows, files = rows_with_files()
    folder = exports.write(tmp_path / "e", rows, files)
    load(folder)
    reconcile(folder)
    assert WorkOrder.objects.get(legacy_id=200).image
    # Tài liệu dùng chung: tài sản, phiếu, kế hoạch; thêm file đính kèm và hình kế hoạch.
    assert Attachment.objects.count() == 5
    written = sorted(stored(tmp_path))
    assert written
    load(folder)
    reconcile(folder)
    assert Attachment.objects.count() == 5
    assert sorted(stored(tmp_path)) == written


def test_failure_after_files_are_written_leaves_nothing(tmp_path: Path) -> None:
    rows, files = rows_with_files()
    rows["ir.attachment"].append(
        exports.row("ir.attachment", 401, name="hong.pdf", res_model="cmms.asset", res_id=101)
    )
    files = [*files, ("ir.attachment.datas", 401, b"%PDF-1.4")]
    folder = exports.write(tmp_path / "e", rows, files)
    # Một thư mục nằm đúng chỗ của file: đọc nó thì lỗi hệ điều hành, sau khi ảnh đã ghi xong.
    broken = folder / "files" / "ir.attachment.datas" / "401"
    broken.unlink()
    broken.mkdir()
    with pytest.raises(OSError):
        load(folder)
    assert stored(tmp_path) == []
    assert not Asset.objects.exists()
    assert not Attachment.objects.exists()
