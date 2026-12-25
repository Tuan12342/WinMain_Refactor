"""Kiểm và đặt tên cho file cũ, như file người dùng tải lên."""

from __future__ import annotations

import re
import zipfile
from io import BytesIO
from pathlib import Path

from django.core.files.base import ContentFile

from apps.core.chatter.files import OLE, validate_upload

SIGNATURES = (
    (b"%PDF-", ".pdf"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"GIF8", ".gif"),
    (b"AC10", ".dwg"),
)
OLE_STREAMS = (("WordDocument", ".doc"), ("Workbook", ".xls"), ("PowerPoint Document", ".ppt"))
OFFICE_FOLDERS = (("word/", ".docx"), ("xl/", ".xlsx"), ("ppt/", ".pptx"))


def guess_suffix(data: bytes) -> str:
    """Tài liệu cũ chỉ có tên do người dùng gõ, thường không có đuôi file."""
    for signature, suffix in SIGNATURES:
        if data.startswith(signature):
            return suffix
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data.startswith(OLE):
        found = (suffix for name, suffix in OLE_STREAMS if name.encode("utf-16-le") in data)
        return next(found, "")
    if data.startswith(b"PK"):
        try:
            names = zipfile.ZipFile(BytesIO(data)).namelist()
        except (zipfile.BadZipFile, ValueError, NotImplementedError):
            return ""
        for folder, suffix in OFFICE_FOLDERS:
            if any(item.startswith(folder) for item in names):
                return suffix
    return ""


def clean_upload(name: str, data: bytes) -> ContentFile[bytes]:
    """File đã kiểm, tên có đuôi đúng với nội dung. Không nhận được thì ném ValidationError."""
    name = re.sub(r"[\r\n\t/\\]+", " ", name).strip() or "Tài liệu"
    suffix = guess_suffix(data)
    same = {suffix, ".jpeg"} if suffix == ".jpg" else {suffix}
    if suffix and Path(name).suffix.lower() not in same:
        name += suffix
    if len(name) > 255:
        end = Path(name).suffix
        name = name[: 255 - len(end)] + end
    upload = ContentFile(data, name=name)
    validate_upload(upload)
    return upload
