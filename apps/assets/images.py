"""Bốn ảnh của tài sản. Ảnh luôn được vẽ lại thành file mới, nên metadata (toạ độ GPS, máy chụp)
và mọi dữ liệu gắn kèm không vào hệ thống."""

from __future__ import annotations

import struct
import warnings
from functools import partial
from io import BytesIO
from threading import Lock
from typing import TYPE_CHECKING, Any

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from PIL import Image, ImageOps

from apps.core.chatter.services import log_event
from apps.core.files import delete_files

from .models import Asset, AssetImage
from .services import lock_asset

if TYPE_CHECKING:
    from apps.accounts.models import User

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 25_000_000
"""File nhỏ vẫn có thể bung ra ảnh rất lớn và làm hết bộ nhớ."""
LARGEST_SIZE = (2560, 2560)
"""Ảnh lớn hơn được thu về trong khung này."""
THUMBNAIL_SIZE = (320, 320)
SUFFIXES = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
CONTENT_TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
WRONG_TYPE = "Chỉ nhận ảnh JPG, PNG hoặc WebP."
BAD_FILE = (
    OSError,
    SyntaxError,
    ValueError,
    EOFError,
    LookupError,
    TypeError,
    ArithmeticError,
    struct.error,
    Image.DecompressionBombError,
)
"""Những lỗi Pillow ném ra khi file hỏng, tuỳ chỗ hỏng."""
_one_at_a_time = Lock()


def clean_image(upload: Any) -> tuple[ContentFile[bytes], ContentFile[bytes]]:
    """Trả (ảnh, ảnh nhỏ) đã vẽ lại; ném ValidationError nếu file không dùng được."""
    if upload.size > MAX_BYTES:
        raise ValidationError(f"Ảnh quá {MAX_BYTES // 1024 // 1024} MB.")
    try:
        with warnings.catch_warnings():
            # Mốc cảnh báo của Pillow cao hơn mốc ở đây; ta tự kiểm số điểm ảnh bên dưới.
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            source = Image.open(upload, formats=tuple(SUFFIXES))
        if source.width * source.height > MAX_PIXELS:
            raise ValidationError("Ảnh có quá nhiều điểm ảnh. Giảm kích thước rồi tải lại.")
        # Mỗi lần một ảnh: ảnh 25 triệu điểm chiếm tới vài trăm MB lúc xử lý.
        with _one_at_a_time:
            return redraw(source)
    except BAD_FILE as error:
        raise ValidationError(WRONG_TYPE) from error


def redraw(source: Any) -> tuple[ContentFile[bytes], ContentFile[bytes]]:
    # Ảnh JPEG kèm ảnh phụ của điện thoại được Pillow gọi là MPO.
    kind = "JPEG" if source.format == "MPO" else str(source.format)
    # JPEG: chỉ giải mã ở cỡ gần đủ dùng. Định dạng khác thì lệnh này không làm gì.
    source.draft("RGB", LARGEST_SIZE)
    if kind == "JPEG":
        image = source if source.mode == "RGB" else source.convert("RGB")
    else:
        image = source if source.mode in {"RGB", "RGBA"} else source.convert("RGBA")
    # Thu nhỏ tại chỗ trước khi xoay, để không giữ hai bản cỡ đầy đủ.
    image.thumbnail(LARGEST_SIZE)
    # Xoay theo hướng chụp trước khi bỏ metadata, vì hướng nằm trong đó.
    image = ImageOps.exif_transpose(image)
    # Pillow chép lại vài mục trong `info` (ghi chú JPEG, ICC) khi lưu.
    image.info = {}
    small = image.copy()
    small.thumbnail(THUMBNAIL_SIZE)
    return encode(image, kind), encode(small, kind)


def encode(image: Image.Image, kind: str) -> ContentFile[bytes]:
    output = BytesIO()
    options: dict[str, Any] = {} if kind == "PNG" else {"quality": 90}
    image.save(output, kind, **options)
    return ContentFile(output.getvalue(), name=f"image.{SUFFIXES[kind]}")


def set_image(asset: Asset, slot: int, upload: Any, *, by: User) -> AssetImage:
    file, thumbnail = clean_image(upload)
    saved: list[str] = []
    try:
        with transaction.atomic():
            current = lock_asset(asset.pk, by)
            replaced = _remove(current, slot)
            image = AssetImage(
                asset=current,
                slot=slot,
                created_by=by,
                updated_by=by,
            )
            for stored, content in ((image.file, file), (image.thumbnail, thumbnail)):
                stored.save(str(content.name), content, save=False)
                saved.append(str(stored.name))
            image.save()
            old = "Có ảnh" if replaced else ""
            log_event(current, "images", f"Ảnh {slot}", old, "Ảnh mới", by)
    except Exception:
        # Transaction huỷ thì file đã ghi thành rác.
        delete_files(saved)
        raise
    return image


@transaction.atomic
def remove_image(asset: Asset, slot: int, *, by: User) -> None:
    current = lock_asset(asset.pk, by)
    if _remove(current, slot):
        log_event(current, "images", f"Ảnh {slot}", "Có ảnh", "", by)


def _remove(asset: Asset, slot: int) -> bool:
    image = AssetImage.objects.filter(asset=asset, slot=slot).first()
    if image is None:
        return False
    names = names_of(image)
    image.delete()
    transaction.on_commit(partial(delete_files, names), robust=True)
    return True


def names_of(image: AssetImage) -> list[str]:
    return [str(image.file.name), str(image.thumbnail.name)]
