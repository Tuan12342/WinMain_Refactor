from __future__ import annotations

from typing import Any

import factory
import factory.django
from django.contrib.auth.models import Group, Permission
from django.utils import timezone
from django.utils.crypto import get_random_string

from apps.accounts.models import Employee, User
from apps.accounts.roles import ROLES
from apps.assets.models import Asset, AssetCategory, AssetClass, Site
from apps.assets.services import create_asset
from apps.catalogs.models import ErrorType, Uom
from apps.meters.models import Meter
from apps.repair_requests.models import RepairRequest
from apps.repair_requests.states import State
from apps.workorders.models import WorkOrder
from apps.workorders.services import create_work_order
from apps.workorders.statuses import Status

PASSWORD = get_random_string(20)


class UserFactory(factory.django.DjangoModelFactory[User]):
    class Meta:
        model = User
        skip_postgeneration_save = True

    username = factory.declarations.Sequence(lambda n: f"nhanvien{n}")
    password = factory.django.Password(PASSWORD)
    must_change_password = False


def grant_role(user: User, *keys: str) -> User:
    """Cần fixture `roles`."""
    user.groups.add(*Group.objects.filter(name__in=[ROLES[key].group_name for key in keys]))
    # has_perm nhớ kết quả trong đối tượng; trả bản mới để không dùng quyền cũ.
    return User.objects.get(pk=user.pk)


def grant_workflow(user: User) -> User:
    """Mọi quyền chuyển trạng thái phiếu. Chúng được cấp riêng từng người, không theo vai trò."""
    user.user_permissions.add(*Permission.objects.filter(codename__startswith="wo_"))
    return User.objects.get(pk=user.pk)


def make_asset(
    name: str, parent: Asset | None = None, by: User | None = None, **fields: Any
) -> Asset:
    fields.setdefault("category", AssetCategory.objects.get(depth=1, sys_code=AssetClass.EQUIPMENT))
    owner = by or User.objects.filter(is_superuser=True).first()
    if owner is None:
        owner = UserFactory.create(is_superuser=True)
    return create_asset(parent=parent, by=owner, name=name, **fields)


def make_site(name: str, root: Asset | None, *users: User) -> Site:
    site = Site.objects.create(name=name, root=root)
    site.users.add(*users)
    return site


def make_work_order(
    asset: Asset, name: str = "Thay dầu", status: int = Status.OPEN, **fields: Any
) -> WorkOrder:
    fields.setdefault("by", None)
    return create_work_order(asset=asset, name=name, status=status, **fields)


def make_repair_request(
    asset: Asset, name: str = "Bơm rung mạnh", state: str = State.NEW, **fields: Any
) -> RepairRequest:
    fields.setdefault("arising_at", timezone.now())
    fields.setdefault("detail", "Rung và nóng")
    if "detected_by" not in fields:
        fields["detected_by"] = Employee.objects.get_or_create(name="Người trực")[0]
    if "error_type" not in fields:
        fields["error_type"] = ErrorType.objects.get_or_create(name="Phần Cơ khí")[0]
    return RepairRequest.objects.create(asset=asset, name=name, state=state, **fields)


def make_meter(asset: Asset, name: str = "Giờ chạy", uom: str = "Giờ", **fields: Any) -> Meter:
    unit = Uom.objects.get_or_create(name=uom)[0]
    return Meter.objects.create(asset=asset, name=name, uom=unit, **fields)
