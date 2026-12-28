"""Bảng phiếu hai dòng: đủ thông tin trên màn hình mà không đổi file Excel."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from io import BytesIO
from typing import Any

import pytest
from django.test import Client
from openpyxl import load_workbook

from apps.core.lists.definition import Column, register_list
from apps.core.lists.table import QuickTab
from apps.workorders.statuses import Status, overdue, start_of_today
from apps.workorders.tones import due_note
from tests.factories import make_work_order

from .conftest import LIST_URL, Plant, definition, names

pytestmark = pytest.mark.django_db


@pytest.mark.fr("FR-070")
def test_excel_keeps_every_column(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    reply: Any = client.get(f"{LIST_URL}export/?view=list")
    sheet = load_workbook(BytesIO(b"".join(reply.streaming_content))).active
    assert sheet is not None
    assert [cell.value for cell in next(sheet.iter_rows())] == [
        "Mã",
        "Tên",
        "Trạng thái",
        "Tài sản",
        "Mã tài sản",
        "Người giải quyết",
        "Độ ưu tiên",
        "Loại bảo trì",
        "Bắt đầu dự kiến",
        "Kết thúc dự kiến",
        "Bắt đầu thực tế",
        "Kết thúc thực tế",
        "Dự án",
        "Chi phí dự kiến",
        "Chi phí thực tế",
    ]


def test_screen_shows_six_columns_with_second_lines(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    page = client.get(f"{LIST_URL}?view=list&preset=overdue")
    assert [header.label for header in page.context["headers"]] == [
        "Mã",
        "Tên phiếu, tài sản",
        "Trạng thái",
        "Người giải quyết",
        "Hạn",
        "Ưu tiên",
    ]
    body = page.content.decode()
    assert "Xưởng Clinker / Máy nghiền" in body
    assert "Quá hạn 1 ngày" in body
    assert "Chưa giao" in client.get(f"{LIST_URL}?view=list").content.decode()


def at(days: int, hours: int = 0) -> datetime:
    return start_of_today() + timedelta(days=days, hours=hours)


@pytest.mark.parametrize(
    ("status", "due", "generated", "expected"),
    [
        (Status.OPEN, (-1, 12), False, "Quá hạn 1 ngày"),
        (Status.OPEN, (0, 0), False, "Quá hạn 1 ngày"),
        (Status.OPEN, (-2, 0), False, "Quá hạn 2 ngày"),
        (Status.REQUESTED, (-2, 23), False, "Quá hạn 2 ngày"),
        (Status.OPEN, (-1, 12), True, "Quá hạn 1 ngày, tự sinh"),
        (Status.OPEN, (1, 0), False, None),
        (Status.OPEN, (0, 12), True, None),
        (Status.DONE, (-5, 0), False, None),
        (Status.CANCELLED, (-5, 0), False, None),
        (Status.OPEN, None, False, None),
    ],
)
def test_due_note(
    plant: Plant, status: int, due: tuple[int, int] | None, generated: bool, expected: str | None
) -> None:
    order = make_work_order(
        plant.machine, status=status, planned_end=due and at(*due), generated_open=generated
    )
    note = due_note(order)
    assert (note.text if note else None) == expected
    # Câu nhắc và tab Quá hạn phải nói cùng một điều.
    assert type(order).objects.filter(overdue(), pk=order.pk).exists() is (note is not None)


def test_old_sort_link_still_works(client: Client, plant: Plant) -> None:
    make_work_order(plant.machine, "Sau")
    client.force_login(plant.manager)
    for sort, reverse in (("asset_name", False), ("-asset_name", True)):
        rows = client.get(f"{LIST_URL}?view=list&sort={sort}").context["rows"]
        assets = [row.asset.name for row in rows]
        assert assets == sorted(assets, reverse=reverse)
        assert len(set(assets)) == 2


def test_saved_filter_with_two_tab_presets_still_narrows(plant: Plant) -> None:
    assert names(plant.manager, "preset=mine&preset=unfinished&sort=planned_end") == {"Mở, trễ"}


@pytest.mark.parametrize(
    "wrong",
    [
        {"table_columns": (Column("khong_co", "Lạ", "khong_co"),)},
        {"quick_tabs": {"khong_co": QuickTab("Lạ")}},
        {"quick_tabs": {"mine": QuickTab("Của tôi", wider="khong_co")}},
        {"inline_filters": ("khong_co",)},
    ],
)
def test_wrong_table_declaration_is_refused(wrong: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="khong_co"):
        register_list(replace(definition(), key="thu", **wrong))
