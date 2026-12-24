from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from PIL import Image

from apps.accounts.models import User
from apps.assets import images
from apps.assets.images import THUMBNAIL_SIZE, clean_image, remove_image, set_image
from apps.assets.models import AssetImage
from tests.factories import grant_role, make_asset, make_site
from tests.scoping import make_two_sites

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-012")]
SECRET = b"toa-do-bi-mat"


def picture(kind: str = "JPEG", size: tuple[int, int] = (800, 400), **options: Any) -> Any:
    output = BytesIO()
    Image.new("RGB", size, "red").save(output, kind, **options)
    return SimpleUploadedFile(f"anh.{kind.lower()}", output.getvalue())


def test_metadata_is_removed_and_photo_is_upright() -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # hướng chụp: phải xoay 90 độ
    exif[0x010E] = SECRET.decode()
    upload = picture(exif=exif, comment=SECRET)
    assert SECRET in upload.read()
    upload.seek(0)
    for file, size in zip(clean_image(upload), ((400, 800), (160, 320)), strict=True):
        data = file.read()
        assert SECRET not in data
        result = Image.open(BytesIO(data))
        assert result.size == size
        assert not result.getexif()


@pytest.mark.parametrize("kind", ["PNG", "WEBP"])
def test_other_kinds_keep_transparency(kind: str) -> None:
    output = BytesIO()
    Image.new("RGBA", (500, 500), (0, 0, 0, 0)).save(output, kind)
    file, small = clean_image(SimpleUploadedFile("anh.bin", output.getvalue()))
    assert Image.open(BytesIO(file.read())).mode == "RGBA"
    assert Image.open(BytesIO(small.read())).size == THUMBNAIL_SIZE


def test_unusable_files_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    whole = picture().read()
    for data in (b"", b"<svg/>", whole[: len(whole) // 2]):
        with pytest.raises(ValidationError, match="JPG, PNG"):
            clean_image(SimpleUploadedFile("anh.jpg", data))
    with pytest.raises(ValidationError, match="JPG, PNG"):
        clean_image(picture("GIF"))
    monkeypatch.setattr(images, "MAX_PIXELS", 1000)
    with pytest.raises(ValidationError, match="điểm ảnh"):
        clean_image(picture())
    monkeypatch.setattr(images, "MAX_BYTES", 10)
    with pytest.raises(ValidationError, match="quá"):
        clean_image(picture())


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_replaced_and_removed_files_leave_the_disk(tmp_path: Path) -> None:
    machine = make_asset("Máy")
    owner = machine.created_by
    assert owner is not None

    def on_disk() -> int:
        return sum(1 for item in tmp_path.rglob("*") if item.is_file())

    set_image(machine, 1, picture(), by=owner)
    set_image(machine, 1, picture("PNG"), by=owner)
    assert (AssetImage.objects.count(), on_disk()) == (1, 2)
    remove_image(machine, 1, by=owner)
    assert (AssetImage.objects.count(), on_disk()) == (0, 0)


@pytest.mark.fr("FR-001")
def test_image_view_is_scoped(client: Client) -> None:
    sites = make_two_sites()
    for site in (sites.site_a, sites.site_b):
        assert site.root is not None
        assert site.root.created_by is not None
        set_image(site.root, 1, picture(), by=site.root.created_by)
    assert sites.site_a.root is not None
    assert sites.site_b.root is not None
    client.force_login(sites.user_a)
    own = f"/assets/{sites.site_a.root.pk}/images/"
    page = client.get(f"{own}1/?size=thumb")
    assert (page.status_code, page["Content-Type"]) == (200, "image/jpeg")
    assert "private" in page["Cache-Control"]
    assert client.get(f"{own}2/").status_code == 404
    assert client.get(f"/assets/{sites.site_b.root.pk}/images/1/").status_code == 404
    assert client.post(f"{own}1/", {"file": picture()}).status_code == 403


def test_upload_and_refusal_show_in_gallery(client: Client, user: User, roles: None) -> None:
    root = make_asset("Xưởng")
    make_site("A", root, user)
    client.force_login(grant_role(user, "asset_staff"))
    url = f"/assets/{root.pk}/images/"
    assert "size=thumb" in client.post(f"{url}4/", {"file": picture()}).content.decode()
    bad = client.post(f"{url}4/", {"file": SimpleUploadedFile("a.jpg", b"x")}).content.decode()
    assert "Chỉ nhận ảnh" in bad
    assert root.images.count() == 1
    assert client.post(f"{url}5/", {"file": picture()}).status_code == 404
    client.post(f"{url}4/", {"action": "delete"})
    assert root.images.count() == 0


def test_big_photo_is_scaled_down() -> None:
    file, small = clean_image(picture("PNG", (6000, 3000)))
    assert Image.open(BytesIO(file.read())).size == (2560, 1280)
    assert Image.open(BytesIO(small.read())).size == (320, 160)
