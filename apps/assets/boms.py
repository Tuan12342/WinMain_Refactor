from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import transaction

from apps.catalogs.models import BomLine
from apps.core.chatter.services import log_event

from .models import Asset, AssetPart
from .services import lock_asset

if TYPE_CHECKING:
    from apps.accounts.models import User


@transaction.atomic
def add_parts_from_boms(asset: Asset, *, by: User) -> int:
    """Thêm vật tư còn thiếu từ các BOM đã chọn. Vật tư đã có thì giữ nguyên dòng người dùng nhập.

    Hai BOM có cùng vật tư thì lấy dòng của BOM đứng trước theo tên.
    """
    current = lock_asset(asset.pk, by)
    lines = (
        BomLine.objects.filter(bom__in=current.boms.all(), part__active=True)
        .exclude(part__in=current.parts.values("part"))
        .select_related("part")
        .order_by("bom__name", "bom", "pk")
    )
    missing: dict[int, BomLine] = {}
    for line in lines:
        missing.setdefault(line.part_id, line)
    AssetPart.objects.bulk_create(
        AssetPart(
            asset=current,
            part=line.part,
            quantity=line.quantity,
            price=line.price,
            uom_id=line.uom_id,
            created_by=by,
            updated_by=by,
        )
        for line in missing.values()
    )
    if missing:
        names = ", ".join(str(line.part) for line in missing.values())
        log_event(current, "parts", "Vật tư", "", f"Thêm từ BOM: {names}", by)
    return len(missing)
