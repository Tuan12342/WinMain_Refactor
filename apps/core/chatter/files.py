"""Kiểm file tải lên: đuôi nằm trong danh sách cho phép và nội dung đúng loại của đuôi đó."""

from __future__ import annotations

import zipfile
from collections.abc import Callable
from pathlib import PurePath
from typing import IO, Any

from django.conf import settings
from django.core.exceptions import ValidationError

Check = Callable[[IO[bytes]], bool]
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def starts_with(*signatures: bytes) -> Check:
    def check(file: IO[bytes]) -> bool:
        return file.read(16).startswith(signatures)

    return check


def is_webp(file: IO[bytes]) -> bool:
    head = file.read(12)
    return head[:4] == b"RIFF" and head[8:] == b"WEBP"


def is_office(folder: str) -> Check:
    def check(file: IO[bytes]) -> bool:
        try:
            with zipfile.ZipFile(file) as archive:
                names = archive.namelist()
        except (zipfile.BadZipFile, ValueError, NotImplementedError):
            return False
        # Có vbaProject là file chứa macro đổi đuôi.
        return any(name.startswith(folder) for name in names) and not any(
            name.lower().endswith("vbaproject.bin") for name in names
        )

    return check


def is_text(file: IO[bytes]) -> bool:
    data = file.read()
    if b"\0" in data:
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


ALLOWED: dict[str, Check] = {
    ".pdf": starts_with(b"%PDF-"),
    ".png": starts_with(b"\x89PNG\r\n\x1a\n"),
    ".jpg": starts_with(b"\xff\xd8\xff"),
    ".jpeg": starts_with(b"\xff\xd8\xff"),
    ".gif": starts_with(b"GIF87a", b"GIF89a"),
    ".webp": is_webp,
    ".docx": is_office("word/"),
    ".xlsx": is_office("xl/"),
    ".pptx": is_office("ppt/"),
    ".doc": starts_with(OLE),
    ".xls": starts_with(OLE),
    ".ppt": starts_with(OLE),
    ".dwg": starts_with(b"AC10"),
    ".txt": is_text,
    ".csv": is_text,
}


def validate_upload(upload: Any) -> None:
    limit = settings.ATTACHMENT_MAX_BYTES
    if upload.size > limit:
        raise ValidationError(f"File quá {limit // 1024 // 1024} MB.")
    suffix = PurePath(upload.name).suffix.lower()
    check = ALLOWED.get(suffix)
    if check is None:
        allowed = ", ".join(name.removeprefix(".") for name in ALLOWED)
        raise ValidationError(f"Không nhận loại file này. Các loại được nhận: {allowed}.")
    upload.seek(0)
    matches = check(upload)
    upload.seek(0)
    if not matches:
        raise ValidationError(f"Nội dung file không phải {suffix.removeprefix('.')}.")
