"""Ghép đơn vị tính viết tắt của ERP với danh mục đơn vị tính của web."""

from __future__ import annotations

import unicodedata

from django.db.models import Count

from apps.catalogs.models import Uom

FULL_NAMES = {"M": "MET"}
"""ERP viết tắt bằng ba chữ đầu, bỏ dấu; riêng mét chỉ ghi M."""


def plain(name: str) -> str:
    """`Tấm` → `TAM`"""
    letters = unicodedata.normalize("NFD", name.strip().upper().replace("Đ", "D"))
    return "".join(char for char in letters if not unicodedata.combining(char))


def match_uoms(codes: set[str]) -> dict[str, Uom | None]:
    """Đơn vị nào web chưa có thì là None."""
    exact: dict[str, Uom] = {}
    short: dict[str, Uom] = {}
    # Hai đơn vị viết tắt giống nhau (Cuộn, Cuốn) thì lấy cái nhiều vật tư dùng hơn.
    ranked = Uom.objects.annotate(used=Count("parts")).order_by("-active", "-used", "pk")
    for uom in ranked:
        name = plain(uom.name)
        exact.setdefault(name, uom)
        short.setdefault(name[:3], uom)
    return {
        code: exact.get(FULL_NAMES.get(code, code)) or (short.get(code) if len(code) == 3 else None)
        for code in sorted(codes)
    }
