"""Bảng quyền chép tay từ reference-rules.md mục 1, độc lập với roles.py."""

from __future__ import annotations

from io import StringIO

import pytest
from django.apps import apps
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command

from apps.accounts.management.commands.sync_roles import is_future
from apps.accounts.models import User
from apps.accounts.roles import (
    ACCESS,
    EXTRA_PERMISSIONS,
    FUTURE_MODELS,
    ROLES,
    VIEW_ALL_SITES,
    role_permissions,
)
from tests.factories import UserFactory, grant_role

pytestmark = pytest.mark.fr("FR-074")

MANAGER = {"maintenance_manager"}
LEADER = MANAGER | {"maintenance_leader"}
STAFF = LEADER | {"maintenance_staff"}
MAINTENANCE = STAFF | {"executive", "production_staff", "guest"}
ASSET_MANAGER = {"asset_manager"}
ASSET_STAFF = ASSET_MANAGER | {"asset_staff"}
ASSET = ASSET_STAFF | {"asset_guest"}
ADMIN = {"admin"}
EVERYONE = MAINTENANCE | ASSET | ADMIN
NOBODY: set[str] = set()
CATEGORY_EDITORS = MANAGER | ASSET_STAFF | ADMIN

# bảng: (xem, thêm, sửa, xoá)
MATRIX = {
    "assets.asset": (EVERYONE, ASSET_STAFF, ASSET_STAFF, ASSET_MANAGER),
    "workorders.workorder": (MAINTENANCE, STAFF, STAFF, MANAGER),
    "repair_requests.repairrequest": (MAINTENANCE, MAINTENANCE, MAINTENANCE, MANAGER),
    "planning.maintenanceplan": (MAINTENANCE, NOBODY, NOBODY, NOBODY),
    "planning.timerule": (MAINTENANCE, NOBODY, NOBODY, NOBODY),
    "planning.meterrule": (MAINTENANCE, NOBODY, NOBODY, NOBODY),
    "planning.eventrule": (MAINTENANCE, NOBODY, NOBODY, NOBODY),
    "planning.generationlog": (MANAGER | ADMIN, NOBODY, NOBODY, NOBODY),
    "meters.meter": (EVERYONE, ASSET_STAFF, ASSET_STAFF, NOBODY),
    "meters.meterreading": (EVERYONE, ASSET_STAFF, ASSET_STAFF, NOBODY),
    "catalogs.task": (MAINTENANCE, NOBODY, NOBODY, NOBODY),
    "catalogs.taskgroup": (MAINTENANCE, NOBODY, NOBODY, NOBODY),
    "assets.assetcategory": (EVERYONE, CATEGORY_EDITORS, CATEGORY_EDITORS, ADMIN),
    "assets.assetevent": (EVERYONE, STAFF | ASSET_STAFF, STAFF | ASSET_STAFF, MANAGER),
    "core.generalsetting": (MAINTENANCE, NOBODY, MANAGER, NOBODY),
    "core.exportlog": (ADMIN, NOBODY, NOBODY, NOBODY),
    "inventory.stockitem": (EVERYONE, NOBODY, NOBODY, NOBODY),
    "inventory.stockreport": (ADMIN, ADMIN, NOBODY, NOBODY),
    "assets.site": (ASSET | ADMIN, ADMIN, ADMIN, NOBODY),
    "accounts.user": (ADMIN, ADMIN, ADMIN, NOBODY),
    "assets.project": (MAINTENANCE, LEADER, LEADER, MANAGER),
    "catalogs.workorderstatus": (EVERYONE, NOBODY, NOBODY, NOBODY),
    "catalogs.maintenancetype": (EVERYONE, NOBODY, NOBODY, NOBODY),
}
ACTIONS = ("view", "add", "change", "delete")
FULL = {"add", "change", "delete"}
EXTRA_GRANTS = {
    "plan_create": {
        "planning.maintenanceplan": FULL,
        "planning.timerule": FULL,
        "planning.meterrule": FULL,
        "planning.eventrule": FULL,
        "workorders.workorder": {"add", "change"},
    },
    "task_create": {"catalogs.task": FULL, "catalogs.taskgroup": FULL},
    "meter_entry": {"meters.meter": FULL, "meters.meterreading": FULL},
}
LEGACY_EXTRA_IDS = {
    "wo_to_draft": 132,
    "wo_open": 133,
    "wo_start": 134,
    "wo_request_close": 137,
    "wo_close": 138,
    "wo_bypass": 139,
    "wo_back_to_progress": 140,
    "wo_reopen": 141,
    "task_create": 144,
    "plan_create": 145,
    "meter_entry": 146,
    "wo_check_before_open": 148,
    "wo_check_before_close": 149,
    "wo_reassign_request": 150,
    "wo_reassign_approve": 151,
    "wor_enter_parts": 152,
    "plan_approve": 153,
}


def permission(table: str, action: str) -> str:
    app, model = table.split(".")
    return f"{app}.{action}_{model}"


def test_role_matrix() -> None:
    """Mọi ô: mỗi vai trò × mỗi bảng × bốn hành động."""
    wrong = [
        (role, table, action)
        for table, cells in MATRIX.items()
        for action, allowed in zip(ACTIONS, cells, strict=True)
        for role in ROLES
        if (permission(table, action) in role_permissions(role)) != (role in allowed)
    ]
    assert wrong == []


def test_remaining_catalogs_are_viewed_by_all_and_edited_by_admin() -> None:
    for row in ACCESS:
        for table in set(row.models) - MATRIX.keys():
            for role in ROLES:
                granted = {a for a in ACTIONS if permission(table, a) in role_permissions(role)}
                assert granted == (set(ACTIONS) if role == "admin" else {"view"}), (table, role)


def test_only_admin_sees_all_sites() -> None:
    assert {key for key in ROLES if VIEW_ALL_SITES in role_permissions(key)} == ADMIN


def test_extra_permissions_match_legacy_groups() -> None:
    declared = {extra.codename: extra.legacy_group_id for extra in EXTRA_PERMISSIONS}
    assert declared == LEGACY_EXTRA_IDS


@pytest.mark.parametrize("codename", LEGACY_EXTRA_IDS)
def test_extra_permission_grants_only_its_tables(user: User, codename: str) -> None:
    user.user_permissions.add(
        Permission.objects.get(content_type__app_label="accounts", codename=codename)
    )
    expected = {f"accounts.{codename}"} | {
        permission(table, action)
        for table, actions in EXTRA_GRANTS.get(codename, {}).items()
        for action in actions
    }
    assert user.get_all_permissions() == expected
    user.is_active = False
    assert not user.has_perm(f"accounts.{codename}")


@pytest.mark.usefixtures("roles")
@pytest.mark.parametrize("role", ROLES)
def test_synced_groups_grant_declared_permissions(role: str) -> None:
    user = grant_role(UserFactory.create(), role)
    expected = {name for name in role_permissions(role) if not is_future(name)}
    assert user.get_all_permissions() == expected


def test_future_models_do_not_exist_yet() -> None:
    """Phase nào tạo bảng thì phải xoá nó khỏi FUTURE_MODELS, nếu không vai trò thiếu quyền."""
    installed = {model._meta.label_lower for model in apps.get_models()}
    assert not FUTURE_MODELS & installed
    declared = {table for row in ACCESS for table in row.models}
    assert declared - FUTURE_MODELS <= installed


@pytest.mark.usefixtures("roles")
def test_sync_roles_repairs_groups_and_keeps_user_permissions(user: User) -> None:
    extra = Permission.objects.get(codename="wo_open")
    user.user_permissions.add(extra)
    group = Group.objects.get(name=ROLES["guest"].group_name)
    before = set(group.permissions.all())
    group.permissions.set([extra])
    custom = Group.objects.create(name="Nhóm riêng")
    custom.permissions.add(extra)

    call_command("sync_roles", stdout=StringIO())

    assert set(group.permissions.all()) == before
    assert set(user.user_permissions.all()) == {extra}
    assert set(custom.permissions.all()) == {extra}
    assert Group.objects.count() == len(ROLES) + 1
