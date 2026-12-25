"""Ghi báo cáo tồn kho vào DB."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from django.db import transaction

from apps.catalogs.models import Part, Uom
from apps.core.locks import advisory_xact_lock

from .models import StockItem, StockReport, Warehouse
from .report import Line, Report, ReportProblem
from .units import match_uoms

if TYPE_CHECKING:
    from apps.accounts.models import User

BATCH = 1000


@dataclass
class Plan:
    """Những gì sẽ đổi khi nạp một báo cáo."""

    report: Report
    parts: dict[str, Part] = field(default_factory=dict)
    """Mã ERP → vật tư đã có trên web."""
    new_parts: dict[str, list[Line]] = field(default_factory=dict)
    """Mã vật tư mới → các dòng dùng nó."""
    emptied: list[int] = field(default_factory=list)
    """Dòng tồn không còn trong báo cáo."""
    uoms: dict[str, Uom | None] = field(default_factory=dict)
    """Đơn vị tính của ERP → của web; None là chưa có."""

    @property
    def matched_count(self) -> int:
        return len(self.parts)

    @property
    def new_part_count(self) -> int:
        return len(self.new_parts)

    @property
    def new_uoms(self) -> list[str]:
        return [code for code, uom in self.uoms.items() if uom is None]

    @property
    def warehouses(self) -> list[tuple[str, str, int]]:
        counts = Counter(warehouse for warehouse, _ in self.report.lines)
        return [(code, name, counts[code]) for code, name in self.report.warehouses.items()]


def make_plan(report: Report) -> Plan:
    refuse_older(report)
    refuse_foreign_warehouses(report)
    plan = Plan(report, uoms=match_uoms({line.uom for line in report.lines.values()}))
    linked = {
        item.erp_code: item.part
        for item in StockItem.objects.select_related("part").order_by("-pk")
    }
    by_code: dict[str, Part] = {}
    # Mã trùng thì ưu tiên vật tư đang dùng, rồi tới vật tư có trước.
    for part in Part.objects.exclude(code="").order_by("-active", "pk"):
        by_code.setdefault(part.code.strip().upper(), part)
    for line in report.lines.values():
        code = line.old_code or line.erp_code
        found = linked.get(line.erp_code) or by_code.get(code)
        if found is None:
            plan.new_parts.setdefault(code, []).append(line)
        else:
            plan.parts[line.erp_code] = found
    current = StockItem.objects.filter(warehouse__organization=report.organization)
    plan.emptied = [
        pk
        for pk, warehouse, code in current.exclude(quantity=0).values_list(
            "pk", "warehouse__code", "erp_code"
        )
        if (warehouse, code) not in report.lines
    ]
    return plan


def refuse_older(report: Report) -> None:
    newest = (
        StockReport.objects.filter(organization=report.organization)
        .order_by("-reported_at")
        .first()
    )
    if newest and report.reported_at and report.reported_at < newest.reported_at:
        raise ReportProblem("Báo cáo này cũ hơn báo cáo đang dùng trên web, nên không nạp.")


def refuse_foreign_warehouses(report: Report) -> None:
    taken = Warehouse.objects.filter(code__in=report.warehouses).exclude(
        organization=report.organization
    )
    if warehouse := taken.first():
        raise ReportProblem(
            f"Kho {warehouse.code} đang thuộc đơn vị {warehouse.organization}, không nạp chung "
            f"với {report.organization} được."
        )


@transaction.atomic
def save_report(report: Report, *, by: User) -> StockReport:
    """Tồn của cả đơn vị kho được thay bằng số trong báo cáo."""
    if report.reported_at is None:
        raise ReportProblem("Báo cáo không ghi thời điểm.")
    advisory_xact_lock("stock-report")
    plan = make_plan(report)
    uoms = {
        code: uom or Uom.objects.create(name=code, created_by=by, updated_by=by)
        for code, uom in plan.uoms.items()
    }
    for code, lines in plan.new_parts.items():
        part = Part.objects.create(
            code=code,
            name=lines[0].name[:255],
            uom=uoms[lines[0].uom],
            created_by=by,
            updated_by=by,
        )
        plan.parts |= dict.fromkeys((line.erp_code for line in lines), part)
    record = StockReport.objects.create(
        organization=report.organization,
        reported_at=report.reported_at,
        imported_by=by,
        item_count=len(report.lines),
        new_part_count=plan.new_part_count,
        emptied_count=len(plan.emptied),
    )
    warehouses = {
        code: Warehouse.objects.update_or_create(
            code=code, defaults={"name": name or code, "organization": report.organization}
        )[0]
        for code, name in report.warehouses.items()
    }
    StockItem.objects.filter(pk__in=plan.emptied).update(quantity=0, report=record)
    StockItem.objects.bulk_create(
        [
            StockItem(
                warehouse=warehouses[line.warehouse],
                part=plan.parts[line.erp_code],
                erp_code=line.erp_code,
                quantity=line.quantity,
                uom=uoms[line.uom],
                report=record,
            )
            for line in report.lines.values()
        ],
        batch_size=BATCH,
        update_conflicts=True,
        unique_fields=["warehouse", "erp_code"],
        update_fields=["part", "quantity", "uom", "report"],
    )
    return record
