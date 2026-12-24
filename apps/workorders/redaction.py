"""Che tên của Site khác trong nhật ký phiếu, yêu cầu sửa chữa, thông số và kế hoạch.

Phiếu đi theo tài sản. Tài sản sang Site mới thì người ở đó đọc được nhật ký, trong đó có đường dẫn
tài sản và tên dự án của Site cũ. Che lúc hiện chứ không sửa nhật ký.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from apps.assets.models import SEPARATOR, Asset, Project
from apps.assets.scoping import sees_all_sites, site_root_paths

if TYPE_CHECKING:
    from apps.core.models import ChangeLog
    from apps.meters.models import Meter
    from apps.planning.models import MaintenancePlan
    from apps.repair_requests.models import RepairRequest

    from .models import WorkOrder

OTHER_SITE = "(thuộc Site khác)"


def redact_log(
    record: WorkOrder | RepairRequest | Meter | MaintenancePlan,
    changes: Iterable[ChangeLog],
    user: Any,
) -> None:
    """Sửa trong bộ nhớ các giá trị `user` không được đọc. Không chắc thì che."""
    named = [row for row in changes if row.field in {"asset", "project"}]
    if not named or sees_all_sites(user):
        return
    roots = list(
        Asset.objects.filter(path__in=site_root_paths(user)).values_list("full_name", flat=True)
    )
    projects = set(Project.objects.all().visible_to(user).values_list("name", flat=True))
    # Yêu cầu sửa chữa và thông số không có dự án.
    if project := getattr(record, "project", None):
        projects.add(project.name)

    def readable(field: str, value: str) -> bool:
        if not value:
            return True
        if field == "project":
            return value in projects
        return any(value == root or value.startswith(root + SEPARATOR) for root in roots)

    for row in named:
        if not readable(row.field, row.old_value):
            row.old_value = OTHER_SITE
        if not readable(row.field, row.new_value):
            row.new_value = OTHER_SITE
