"""Test cách ly Site dùng chung. Mọi phase có bảng hoặc màn hình gắn tài sản đều dùng lại.

- Bảng mới gắn tài sản, kể cả gián tiếp qua bảng khác: thêm một dòng vào ISOLATED_MODELS.
- Màn hình mới: gọi `assert_url_isolated`.
- Form mới có ô chọn bản ghi theo Site: gọi `assert_form_rejects_foreign_ids`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django import forms
from django.contrib.auth.models import Permission
from django.db.models import Model
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.assets.fields import ScopedModelChoiceField, ScopedModelMultipleChoiceField
from apps.assets.models import (
    Asset,
    AssetCategory,
    AssetEvent,
    AssetImage,
    AssetPart,
    AssetPartner,
    AssetStatus,
    ImportanceLevel,
    LocationCode,
    LocationHistory,
    Project,
    Site,
)
from apps.catalogs.models import EventType, Part, Partner, Task
from apps.core.models import (
    Attachment,
    ChangeLog,
    Comment,
    DocumentCounter,
    ExportLog,
    Follower,
    GeneralSetting,
    SavedFilter,
    UsedImport,
)
from apps.meters.models import Meter, MeterReading
from apps.planning.models import (
    EventRule,
    GenerationLog,
    MaintenancePlan,
    MeterRule,
    PlanPart,
    RulePart,
    SchedulerHeartbeat,
    TimeRule,
)
from apps.repair_requests.models import RepairRequest, RepairRequestPart
from apps.workorders.models import (
    DowntimeHistory,
    WorkOrder,
    WorkOrderCost,
    WorkOrderPart,
    WorkOrderTask,
)

from .factories import (
    UserFactory,
    make_asset,
    make_meter,
    make_repair_request,
    make_site,
    make_work_order,
)


@dataclass(frozen=True)
class TwoSites:
    """Hai Site tách rời, mỗi Site một người."""

    site_a: Site
    site_b: Site
    user_a: User
    user_b: User


def make_two_sites() -> TwoSites:
    user_a, user_b = make_viewer(), make_viewer()
    site_a = make_site("Site A", make_asset("Xưởng A"), user_a)
    site_b = make_site("Site B", make_asset("Xưởng B"), user_b)
    return TwoSites(site_a, site_b, user_a, user_b)


def make_viewer() -> User:
    """Có mọi quyền xem, để test chỉ còn phụ thuộc vào phạm vi Site."""
    user = UserFactory.create()
    user.user_permissions.add(
        *Permission.objects.filter(
            codename__in=[
                "view_asset",
                "view_workorder",
                "view_repairrequest",
                "view_meter",
                "view_meterreading",
                "view_maintenanceplan",
                "view_generationlog",
            ]
        )
    )
    return User.objects.get(pk=user.pk)


def root_of(site: Site) -> Asset:
    assert site.root is not None
    return site.root


def order_in(site: Site) -> WorkOrder:
    return make_work_order(root_of(site))


def plan_in(site: Site) -> MaintenancePlan:
    return MaintenancePlan.objects.create(name="Kế hoạch", asset=root_of(site))


def rule_in(site: Site) -> TimeRule:
    return TimeRule.objects.create(
        plan=plan_in(site), name="Tuần", frequency=1, anchor_at=timezone.now()
    )


def member_of(site: Site) -> User:
    return site.users.get()


# Cách tạo một bản ghi thuộc Site cho trước, theo từng bảng.
ISOLATED_MODELS: dict[type[Model], Callable[[Site], Model]] = {
    Asset: lambda site: make_asset("Máy", site.root),
    Site: lambda site: site,
    Project: lambda site: Project.objects.create(name="Dự án", site=site),
    AssetImage: lambda site: AssetImage.objects.create(
        asset=root_of(site), slot=1, file="x.png", thumbnail="y.png"
    ),
    AssetPart: lambda site: AssetPart.objects.create(
        asset=root_of(site), part=Part.objects.create(name="Vòng bi")
    ),
    AssetPartner: lambda site: AssetPartner.objects.create(
        asset=root_of(site), partner=Partner.objects.create(name="SKF"), role="supplier"
    ),
    AssetEvent: lambda site: AssetEvent.objects.create(
        asset=root_of(site),
        event_type=EventType.objects.create(name="Va đập"),
        occurred_at=timezone.now(),
    ),
    LocationHistory: lambda site: LocationHistory.objects.create(
        asset=root_of(site), to_asset=site.root, to_name="x", moved_at=timezone.now()
    ),
    WorkOrder: order_in,
    WorkOrderTask: lambda site: WorkOrderTask.objects.create(
        work_order=order_in(site), task=Task.objects.create(name="Bôi trơn")
    ),
    WorkOrderPart: lambda site: WorkOrderPart.objects.create(
        work_order=order_in(site), part=Part.objects.create(name="Vòng bi")
    ),
    WorkOrderCost: lambda site: WorkOrderCost.objects.create(
        work_order=order_in(site), name="Thuê ngoài"
    ),
    DowntimeHistory: lambda site: DowntimeHistory.objects.create(
        work_order=order_in(site), downtime_from=timezone.now(), downtime_to=timezone.now()
    ),
    RepairRequest: lambda site: make_repair_request(root_of(site)),
    RepairRequestPart: lambda site: RepairRequestPart.objects.create(
        repair_request=make_repair_request(root_of(site)), part=Part.objects.create(name="Vòng bi")
    ),
    Meter: lambda site: make_meter(root_of(site)),
    MeterReading: lambda site: MeterReading.objects.create(
        meter=make_meter(root_of(site)), read_at=timezone.now(), value=1, difference=0
    ),
    MaintenancePlan: plan_in,
    PlanPart: lambda site: PlanPart.objects.create(
        plan=plan_in(site), part=Part.objects.create(name="Vòng bi")
    ),
    TimeRule: rule_in,
    MeterRule: lambda site: MeterRule.objects.create(
        plan=plan_in(site), name="Rung", meter=make_meter(root_of(site)), mode="when", threshold=1
    ),
    EventRule: lambda site: EventRule.objects.create(
        plan=plan_in(site),
        name="Va đập",
        asset=root_of(site),
        event_type=EventType.objects.create(name="Va đập"),
    ),
    RulePart: lambda site: RulePart.objects.create(
        time_rule=rule_in(site), part=Part.objects.create(name="Vòng bi")
    ),
    GenerationLog: lambda site: GenerationLog.objects.create(
        plan=plan_in(site), kind="time", rule_id=1, rule_name="Tuần", result="failed"
    ),
    Comment: lambda site: Comment.objects.create(
        target=order_in(site), author=member_of(site), body="Đã xem"
    ),
    Follower: lambda site: Follower.objects.create(target=order_in(site), user=member_of(site)),
    ChangeLog: lambda site: ChangeLog.objects.create(
        target=site.root, field="name", label="Tên", new_value="Mới"
    ),
    Attachment: lambda site: Attachment.objects.create(
        target=order_in(site), file="x.pdf", name="x.pdf", size=1, uploaded_by=member_of(site)
    ),
    # Không gắn Site nhưng là của riêng từng người.
    SavedFilter: lambda site: SavedFilter.objects.create(
        user=member_of(site), list_key="work-orders", name="Của tôi"
    ),
    ExportLog: lambda site: ExportLog.objects.create(user=member_of(site), title="M4"),
}


# Dữ liệu chung, ai có quyền cũng thấy. Bảng mới phải nằm ở một trong ba chỗ này.
GLOBAL_APPS = {"accounts", "catalogs", "inventory"}
GLOBAL_MODELS: set[type[Model]] = {
    AssetCategory,
    AssetStatus,
    ImportanceLevel,
    LocationCode,
    DocumentCounter,
    GeneralSetting,
    UsedImport,
    SchedulerHeartbeat,
}


def assert_model_isolated(model: type[Model], sites: TwoSites) -> None:
    make = ISOLATED_MODELS[model]
    own, foreign = make(sites.site_a), make(sites.site_b)
    manager: Any = model._default_manager
    visible = set(manager.all().visible_to(sites.user_a))
    assert own in visible
    assert foreign not in visible
    outsider = UserFactory.create()
    assert not manager.all().visible_to(outsider).exists()


def assert_url_isolated(client: Client, user: User, own_url: str, foreign_url: str) -> None:
    """Mở được của mình; của Site khác thì 404 cho cả GET lẫn POST."""
    client.force_login(user)
    assert client.get(own_url).status_code == 200
    assert client.get(foreign_url).status_code == 404
    assert client.post(foreign_url, {}).status_code == 404


def assert_form_rejects_foreign_ids(
    make_form: Callable[[dict[str, Any]], forms.BaseForm],
    foreign: dict[type[Model], Model],
) -> None:
    """Gửi id của Site khác vào từng ô chọn có phạm vi; ô nào cũng phải báo lỗi."""
    scoped = {
        name: field
        for name, field in make_form({}).fields.items()
        if isinstance(field, ScopedModelChoiceField | ScopedModelMultipleChoiceField)
    }
    assert scoped, "form không có ô chọn nào có phạm vi"
    for name, field in scoped.items():
        pk = str(foreign[field.queryset.model].pk)
        value = [pk] if isinstance(field, ScopedModelMultipleChoiceField) else pk
        assert name in make_form({name: value}).errors, name
