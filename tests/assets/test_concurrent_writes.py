"""Hai người cùng ghi vào một tài sản ở hai kết nối thật."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from threading import Event
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, transaction
from django.utils import timezone
from PIL import Image

from apps.accounts.models import User
from apps.assets.boms import add_parts_from_boms
from apps.assets.images import set_image
from apps.assets.models import Asset, AssetImage, AssetPart, Project
from apps.assets.relocation import relocate
from apps.assets.services import delete_asset
from apps.catalogs.models import Bom, BomLine, Part
from apps.workorders.models import WorkOrder
from tests.factories import UserFactory, make_asset, make_site, make_work_order

from .races import overlap, wait_until_blocked

pytestmark = [
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
    pytest.mark.fr("FR-012"),
]


def photo() -> Any:
    output = BytesIO()
    Image.new("RGB", (40, 40), "red").save(output, "JPEG")
    return SimpleUploadedFile("anh.jpg", output.getvalue())


def files_in(folder: Path) -> int:
    return sum(1 for item in folder.rglob("*") if item.is_file())


def spare_asset() -> tuple[Asset, User]:
    owner = UserFactory.create(is_superuser=True)
    return make_asset("Nhập nhầm", make_asset("Xưởng", by=owner), by=owner), owner


def assert_refused_politely(errors: list[BaseException | None]) -> None:
    """Bên thua phải nhận ValidationError; lỗi khác là trang 500."""
    unexpected = [e for e in errors if e is not None and not isinstance(e, ValidationError)]
    assert not unexpected, unexpected


def test_delete_while_a_work_order_is_being_created() -> None:
    machine, owner = spare_asset()
    errors = overlap(lambda: make_work_order(machine), lambda: delete_asset(machine, by=owner))
    assert_refused_politely(errors)
    assert WorkOrder.objects.count() == 1
    assert Asset.objects.filter(pk=machine.pk).exists()


def test_delete_while_a_photo_is_being_uploaded(tmp_path: Path) -> None:
    machine, owner = spare_asset()
    errors = overlap(
        lambda: set_image(machine, 1, photo(), by=owner), lambda: delete_asset(machine, by=owner)
    )
    assert_refused_politely(errors)
    # Còn dòng ảnh nào thì còn đúng hai file của nó, không hơn.
    assert files_in(tmp_path) == 2 * AssetImage.objects.count()


def test_two_uploads_to_one_slot_leave_one_picture(tmp_path: Path) -> None:
    machine, owner = spare_asset()
    errors = overlap(
        lambda: set_image(machine, 1, photo(), by=owner),
        lambda: set_image(machine, 1, photo(), by=owner),
    )
    assert errors == [None, None]
    assert (AssetImage.objects.count(), files_in(tmp_path)) == (1, 2)


@pytest.mark.fr("FR-015")
def test_two_bom_updates_at_once_do_not_double_lines() -> None:
    machine, owner = spare_asset()
    bom = Bom.objects.create(name="Máy")
    BomLine.objects.create(bom=bom, part=Part.objects.create(name="Vòng bi"), quantity=2)
    machine.boms.set([bom])
    errors = overlap(
        lambda: add_parts_from_boms(machine, by=owner),
        lambda: add_parts_from_boms(machine, by=owner),
    )
    assert errors == [None, None]
    assert AssetPart.objects.count() == 1


@pytest.mark.fr("FR-014")
def test_move_waits_for_an_order_that_is_getting_a_project() -> None:
    """Phiếu chưa ghi xong lúc tài sản đổi Site cũng không được mang tên dự án của Site cũ."""
    machine, owner = spare_asset()
    old_root = Asset.objects.get(name="Xưởng")
    project = Project.objects.create(name="Đại tu", site=make_site("A", old_root))
    elsewhere = make_asset("Xưởng B", by=owner)

    def move() -> None:
        relocate(
            machine,
            target=elsewhere,
            location_code=None,
            moved_at=timezone.now(),
            responsible=None,
            reason="",
            by=owner,
        )

    errors = overlap(lambda: make_work_order(machine, project=project), move)
    assert errors == [None, None]
    assert WorkOrder.objects.get().project is None


@pytest.mark.fr("FR-030")
def test_import_and_single_order_do_not_deadlock() -> None:
    """Nhập CSV tạo nhiều phiếu trong một transaction, xen giữa có người tạo một phiếu."""
    first, owner = spare_asset()
    second = make_asset("Quạt", Asset.objects.get(name="Xưởng"), by=owner)
    started = Event()

    def many() -> None:
        try:
            with transaction.atomic():
                make_work_order(first)
                started.set()
                wait_until_blocked()
                make_work_order(second)
        finally:
            started.set()
            connection.close()

    def single() -> None:
        try:
            assert started.wait(timeout=10)
            make_work_order(second)
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        for future in [pool.submit(many), pool.submit(single)]:
            future.result(timeout=30)
    assert WorkOrder.objects.count() == 3
