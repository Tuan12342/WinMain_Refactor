"""Kế hoạch mẫu cho `seed_demo`: đủ ba loại luật, một nửa đã duyệt."""

from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.accounts.models import User
from apps.assets.models import Asset
from apps.catalogs.models import EventType, WorkOrderType
from apps.meters.models import Meter

from .models import EventRule, MaintenancePlan, MeterRule, TimeRule

PLANS = 12


def create_plans(by: User) -> int:
    """Phải gọi bên trong transaction, sau khi đã có thông số mẫu."""
    machines = list(Asset.objects.filter(depth=5).order_by("pk")[:PLANS])
    meters = Meter.objects.filter(asset__in=machines, name="Độ rung")
    shaking = {meter.asset_id: meter for meter in meters}
    impact = EventType.objects.get_or_create(name="Va đập")[0]
    kind = WorkOrderType.objects.order_by("pk").first()
    now = timezone.now()
    for number, machine in enumerate(machines):
        approved = number % 2 == 0
        plan = MaintenancePlan.objects.create(
            name=f"Bảo dưỡng {machine.name}",
            code=f"KH-{number + 1:03d}",
            asset=machine,
            work_order_type=kind,
            completion_days=1 + number % 3,
            overview="Kiểm tra, bôi trơn và siết lại bu lông.",
            approved=approved,
            approved_by=by if approved else None,
            approved_at=now if approved else None,
            created_by=by,
            updated_by=by,
        )
        TimeRule.objects.create(
            plan=plan,
            name="Kiểm tra định kỳ",
            anchor_at=now + timedelta(days=number + 1),
            frequency=1 + number % 2,
            unit="weeks" if number % 3 else "months",
        )
        if meter := shaking.get(machine.pk):
            MeterRule.objects.create(
                plan=plan, name="Rung quá mức", meter=meter, mode="when", threshold=6
            )
        EventRule.objects.create(
            plan=plan, name="Kiểm tra sau va đập", asset=machine, event_type=impact
        )
    return len(machines)
