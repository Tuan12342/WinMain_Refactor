"""Ghi kế hoạch từ form sửa, kèm nhật ký và việc gỡ duyệt (KB-08)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from apps.core.chatter.services import record_changes, snapshot
from apps.workorders.changes import log_related, related_ids, sites_of
from apps.workorders.redaction import OTHER_SITE

from .services import revoke_approval

if TYPE_CHECKING:
    from .models import MaintenancePlan


class PlanEdit:
    """Tạo trước khi form kiểm dữ liệu, vì lúc kiểm form đã ghi đè vào `instance`."""

    def __init__(self, plan: MaintenancePlan, form: Any) -> None:
        self.plan, self.form = plan, form
        self.logged = [name for name in form.fields if name != "related_assets"]
        self.before = snapshot(plan, self.logged)
        self.related = related_ids(plan)
        self.sites = sites_of(plan.asset)

    def save(self) -> bool:
        """Gọi trong transaction đang giữ khoá kế hoạch. Trả True nếu kế hoạch phải duyệt lại."""
        if not self.form.has_changed():
            return False
        by, changed = self.form.user, set(self.form.changed_data)
        self.form.save()
        if "asset" in changed and sites_of(self.plan.asset) - self.sites:
            # Người ở Site mới không được đọc tên tài sản, dự án của Site cũ qua nhật ký.
            self.before |= {
                name: OTHER_SITE for name in ("asset", "project") if self.before.get(name)
            }
        names = [name for name in self.logged if name in changed]
        record_changes(self.plan, self.before, snapshot(self.plan, names), by)
        log_related(self.plan, self.related, by)
        # Phiếu sẽ sinh cho máy khác, nên người duyệt phải xem lại.
        return "asset" in changed and revoke_approval(self.plan, by=by)
