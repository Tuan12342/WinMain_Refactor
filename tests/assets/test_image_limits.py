"""Ảnh hỏng, ảnh quá giới hạn thật, và file còn lại trên đĩa."""

from __future__ import annotations

import random
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import Client
from PIL import Image

from apps.accounts.models import User
from apps.assets.images import MAX_BYTES, clean_image, set_image
from apps.assets.models import AssetImage
from apps.assets.services import delete_asset
from apps.core.models import Attachment
from tests.factories import make_asset

from .conftest import Yard

pytestmark = pytest.mark.fr("FR-012")


def encoded(kind: str, size: tuple[int, int] = (64, 48), mode: str = "RGB") -> bytes:
    output = BytesIO()
    options: dict[str, Any] = {}
    if kind == "JPEG":
        exif = Image.Exif()
        exif[0x0112] = 6
        exif[0x010E] = "ghi chu"
        options["exif"] = exif
    Image.new(mode, size).save(output, kind, **options)
    return output.getvalue()


def files_in(folder: Path) -> int:
    return sum(1 for item in folder.rglob("*") if item.is_file())


@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP"])
def test_damaged_bytes_never_crash(kind: str) -> None:
    """File bị sửa vài byte hoặc cắt cụt: hoặc nhận được, hoặc báo lỗi cho người dùng."""
    original = encoded(kind)
    rng = random.Random(20261224)  # noqa: S311 (cần lặp lại được)
    crashes: dict[str, bytes] = {}
    for _ in range(1500):
        data = bytearray(original)
        for _ in range(rng.randint(1, 8)):
            data[rng.randrange(len(data))] = rng.randrange(256)
        if rng.random() < 0.3:
            del data[rng.randrange(1, len(data)) :]
        try:
            clean_image(SimpleUploadedFile("anh", bytes(data)))
        except ValidationError:
            pass
        except Exception as error:
            crashes.setdefault(f"{type(error).__name__}: {error}", bytes(data))
    assert not crashes, list(crashes)


def test_real_size_limits() -> None:
    padded = encoded("JPEG") + b"\0" * MAX_BYTES
    with pytest.raises(ValidationError, match="quá 5 MB"):
        clean_image(SimpleUploadedFile("to.jpg", padded))
    # File vài chục KB nhưng bung ra hơn 25 triệu điểm ảnh.
    wide = encoded("PNG", (5000, 5001), "1")
    assert len(wide) < MAX_BYTES
    with pytest.raises(ValidationError, match="điểm ảnh"):
        clean_image(SimpleUploadedFile("bom.png", wide))


@pytest.mark.django_db
def test_post_without_file_shows_an_error(client: Client, yard: Yard) -> None:
    page = client.post(yard.url("images/1/"), {})
    assert page.status_code == 200
    assert 'role="alert"' in page.content.decode()
    assert not AssetImage.objects.exists()


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_deleting_an_asset_removes_its_files(tmp_path: Path, admin: User) -> None:
    machine = make_asset("Máy", make_asset("Xưởng"))
    set_image(machine, 1, SimpleUploadedFile("a.jpg", encoded("JPEG")), by=admin)
    set_image(machine, 2, SimpleUploadedFile("a.png", encoded("PNG")), by=admin)
    Attachment.objects.create(
        target=machine,
        file=ContentFile(b"x", name="hd.pdf"),
        name="hd.pdf",
        size=1,
        uploaded_by=admin,
    )
    assert files_in(tmp_path) == 5
    delete_asset(machine, by=admin)
    assert files_in(tmp_path) == 0


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_refused_insert_leaves_no_file(tmp_path: Path, admin: User) -> None:
    """DB từ chối dòng ảnh (ở đây: ô 5) thì file vừa ghi cũng phải được dọn."""
    machine = make_asset("Máy")
    with pytest.raises(IntegrityError):
        set_image(machine, 5, SimpleUploadedFile("a.jpg", encoded("JPEG")), by=admin)
    assert files_in(tmp_path) == 0
