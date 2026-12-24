"""Dữ liệu mẫu của `seed_demo`: cây tài sản và người dùng. Luôn sinh ra cùng một kết quả."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group, Permission

from apps.accounts.models import Department, Employee, Job, User
from apps.accounts.roles import EXTRA_PERMISSIONS, ROLES

from .models import SEPARATOR, Asset, AssetCategory, AssetClass, AssetStatus, ImportanceLevel, Site
from .services import lock_asset_tree

WORKSHOPS = ("Xưởng Nguyên liệu (mẫu)", "Xưởng Clinker (mẫu)", "Xưởng Xi măng (mẫu)")
# (tên cấp, số nút của cấp trong một xưởng). Tổng 1.200 nút, sâu 9 cấp.
LEVELS = (
    ("Xưởng", 1),
    ("Công đoạn", 3),
    ("Khu vực", 9),
    ("Dây chuyền", 30),
    ("Máy", 90),
    ("Cụm", 200),
    ("Bộ phận", 300),
    ("Chi tiết", 350),
    ("Linh kiện", 217),
)
LOCATION_DEPTH = 3
USERS_PER_ROLE = 3
STAFF_EXTRAS = ("wo_start", "wo_request_close", "meter_entry")


def create_assets(by: User) -> list[Site]:
    """Phải gọi bên trong transaction."""
    lock_asset_tree()
    sites = []
    for number, name in enumerate(WORKSHOPS, start=1):
        root_pk = Asset.objects.load_bulk([_workshop_tree(number, name, by)], bulk_create=True)[0]
        site = Site.objects.create(name=name, root_id=root_pk, created_by=by, updated_by=by)
        sites.append(site)
    return sites


def _workshop_tree(number: int, workshop: str, by: User) -> dict[str, Any]:
    category = {node.sys_code: node.pk for node in AssetCategory.objects.filter(depth=1)}
    statuses = list(AssetStatus.objects.values_list("pk", flat=True))
    levels = list(ImportanceLevel.objects.values_list("pk", flat=True))
    parents: list[dict[str, Any]] = []
    root: dict[str, Any] = {}
    for depth, (label, count) in enumerate(LEVELS, start=1):
        asset_class = AssetClass.LOCATION if depth <= LOCATION_DEPTH else AssetClass.EQUIPMENT
        nodes = []
        for index in range(count):
            name = workshop if depth == 1 else f"{label} {index + 1:03}"
            parent = parents[index % len(parents)] if parents else None
            prefix = f"{parent['data']['full_name']}{SEPARATOR}" if parent else ""
            node = {
                "data": {
                    "name": name,
                    "full_name": prefix + name,
                    "code": f"MAU-{number}-{depth}-{index + 1:03}",
                    "category": category[asset_class],
                    "asset_class": int(asset_class),
                    "status": statuses[index % len(statuses)],
                    "importance": levels[index % len(levels)],
                    "created_by": by.pk,
                    "updated_by": by.pk,
                },
                "children": [],
            }
            if parent:
                parent["children"].append(node)
            else:
                root = node
            nodes.append(node)
        parents = nodes
    return root


def create_users(sites: list[Site], password: str) -> Iterator[User]:
    hashed = make_password(password)
    account_permissions = Permission.objects.filter(content_type__app_label="accounts")
    extra_permissions = account_permissions.filter(
        codename__in=[extra.codename for extra in EXTRA_PERMISSIONS]
    )
    department = Department.objects.create(name="Phòng Kỹ thuật (mẫu)")
    job = Job.objects.create(name="Nhân viên (mẫu)")
    for role in ROLES.values():
        group = Group.objects.get(name=role.group_name)
        for index in range(USERS_PER_ROLE):
            user = User.objects.create(
                username=f"mau.{role.key}.{index + 1}",
                last_name=role.label,
                first_name=f"Mẫu {index + 1}",
                password=hashed,
                must_change_password=False,
            )
            user.groups.add(group)
            if role.key in {"maintenance_manager", "maintenance_leader"}:
                user.user_permissions.set(extra_permissions)
            elif role.key == "maintenance_staff":
                user.user_permissions.set(account_permissions.filter(codename__in=STAFF_EXTRAS))
            if role.key != "admin":
                sites[index % len(sites)].users.add(user)
            Employee.objects.create(
                name=user.get_full_name(), user=user, department=department, job=job
            )
            yield user
