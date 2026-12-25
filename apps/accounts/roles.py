"""Vai trò và quyền. Nguồn: reference-rules.md mục 1 của kế hoạch P1.

File này chỉ là dữ liệu. Lệnh `sync_roles` ghi vai trò vào Group; `backends.py` dùng phần quyền lẻ.
"""

from __future__ import annotations

from dataclasses import dataclass

VIEW_ALL_SITES = "accounts.view_all_sites"


@dataclass(frozen=True)
class Role:
    key: str
    label: str
    group_name: str
    legacy_group_id: int
    includes: str | None = None
    """Vai trò ngay dưới; vai trò này có mọi quyền của nó."""


MAINTENANCE_ROLES = (
    Role("maintenance_manager", "Quản lý", "Bảo trì / Quản lý", 47, "maintenance_leader"),
    Role("maintenance_leader", "Trưởng nhóm", "Bảo trì / Trưởng nhóm", 65, "maintenance_staff"),
    Role("maintenance_staff", "Nhân viên bảo trì", "Bảo trì / Nhân viên bảo trì", 66, "executive"),
    Role("executive", "Lãnh đạo (chỉ xem)", "Bảo trì / Lãnh đạo", 68, "production_staff"),
    Role("production_staff", "Nhân viên sản xuất", "Bảo trì / Nhân viên sản xuất", 85, "guest"),
    Role("guest", "Khách", "Bảo trì / Khách", 67),
)
ASSET_ROLES = (
    Role("asset_manager", "Quản lý", "Tài sản / Quản lý", 131, "asset_staff"),
    Role("asset_staff", "Nhân viên", "Tài sản / Nhân viên", 130, "asset_guest"),
    Role("asset_guest", "Khách (chỉ xem)", "Tài sản / Khách", 129),
)
ADMIN_ROLE = Role("admin", "Quản trị hệ thống", "Quản trị hệ thống", 1)
ROLES = {role.key: role for role in (*MAINTENANCE_ROLES, *ASSET_ROLES, ADMIN_ROLE)}
GROUP_NAMES = [role.group_name for role in ROLES.values()]

MAINTENANCE = ("guest",)
EVERYONE = ("guest", "asset_guest", "admin")
ADMIN = ("admin",)


@dataclass(frozen=True)
class Access:
    """Một dòng của bảng quyền. Mỗi ô ghi vai trò thấp nhất được phép."""

    models: tuple[str, ...]
    view: tuple[str, ...]
    add: tuple[str, ...] = ()
    change: tuple[str, ...] = ()
    delete: tuple[str, ...] = ()


ASSET_CATALOG_EDITORS = ("maintenance_manager", "asset_staff", "admin")
EVENT_EDITORS = ("maintenance_staff", "asset_staff")

ACCESS = (
    Access(("assets.asset",), EVERYONE, ("asset_staff",), ("asset_staff",), ("asset_manager",)),
    Access(
        ("workorders.workorder",),
        MAINTENANCE,
        ("maintenance_staff",),
        ("maintenance_staff",),
        ("maintenance_manager",),
    ),
    Access(
        ("repair_requests.repairrequest",),
        MAINTENANCE,
        MAINTENANCE,
        MAINTENANCE,
        ("maintenance_manager",),
    ),
    Access(
        (
            "planning.maintenanceplan",
            "planning.timerule",
            "planning.meterrule",
            "planning.eventrule",
        ),
        MAINTENANCE,
    ),
    # Quản trị cũng xem được để thấy cảnh báo của bộ định thời.
    Access(("planning.generationlog",), ("maintenance_manager", "admin")),
    Access(("meters.meter", "meters.meterreading"), EVERYONE, ("asset_staff",), ("asset_staff",)),
    Access(("catalogs.task", "catalogs.taskgroup"), MAINTENANCE),
    Access(
        ("assets.assetcategory",), EVERYONE, ASSET_CATALOG_EDITORS, ASSET_CATALOG_EDITORS, ADMIN
    ),
    Access(
        ("assets.assetevent",), EVERYONE, EVENT_EDITORS, EVENT_EDITORS, ("maintenance_manager",)
    ),
    Access(("core.generalsetting",), MAINTENANCE, change=("maintenance_manager",)),
    Access(("core.exportlog",), ADMIN),
    Access(("inventory.stockitem",), EVERYONE),
    # Nạp báo cáo thì thêm cả vật tư, nên cùng người với danh mục vật tư.
    Access(("inventory.stockreport",), ADMIN, ADMIN),
    Access(("assets.site",), ("asset_guest", "admin"), ADMIN, ADMIN),
    Access(("accounts.user",), ADMIN, ADMIN, ADMIN),
    Access(
        ("assets.project",),
        MAINTENANCE,
        ("maintenance_leader",),
        ("maintenance_leader",),
        ("maintenance_manager",),
    ),
    # Hai danh mục này là quy tắc của hệ thống nên không ai sửa được.
    Access(("catalogs.workorderstatus", "catalogs.maintenancetype"), EVERYONE),
    Access(
        (
            "accounts.employee",
            "accounts.department",
            "accounts.job",
            "assets.assetstatus",
            "assets.importancelevel",
            "assets.locationcode",
            "catalogs.priority",
            "catalogs.errortype",
            "catalogs.errorlevel",
            "catalogs.downtimetype",
            "catalogs.workordertype",
            "catalogs.misccosttype",
            "catalogs.eventtype",
            "catalogs.phasearising",
            "catalogs.uom",
            "catalogs.partner",
            "catalogs.part",
            "catalogs.bom",
        ),
        EVERYONE,
        ADMIN,
        ADMIN,
        ADMIN,
    ),
)

# Bảng của phase sau. Phase nào tạo bảng thì xoá dòng tương ứng ở đây; test sẽ nhắc nếu quên.
FUTURE_MODELS: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ExtraPermission:
    codename: str
    label: str
    legacy_group_id: int
    implies: frozenset[str] = frozenset()


def _on(actions: str, *models: str) -> frozenset[str]:
    """`_on("add change", "a.b")` → {"a.add_b", "a.change_b"}"""
    return frozenset(
        f"{app}.{action}_{name}"
        for app, name in (model.split(".") for model in models)
        for action in actions.split()
    )


EXTRA_PERMISSIONS = (
    ExtraPermission("wo_check_before_open", "Phiếu: kiểm tra trước khi mở", 148),
    ExtraPermission("wo_open", "Phiếu: mở phiếu", 133),
    ExtraPermission("wo_start", "Phiếu: chuyển sang đang thực hiện", 134),
    ExtraPermission("wo_request_close", "Phiếu: gửi yêu cầu đóng", 137),
    ExtraPermission("wo_check_before_close", "Phiếu: kiểm tra lần 1 trước khi đóng", 149),
    ExtraPermission("wo_close", "Phiếu: đóng phiếu", 138),
    ExtraPermission("wo_bypass", "Phiếu: huỷ phiếu (bỏ qua)", 139),
    ExtraPermission("wo_back_to_progress", "Phiếu: trở về đang thực hiện", 140),
    ExtraPermission("wo_reopen", "Phiếu: mở lại phiếu", 141),
    ExtraPermission("wo_to_draft", "Phiếu: trở về nháp", 132),
    ExtraPermission("wo_reassign_request", "Phiếu: đề xuất phân công lại", 150),
    ExtraPermission("wo_reassign_approve", "Phiếu: duyệt phân công lại", 151),
    ExtraPermission("wor_enter_parts", "Yêu cầu sửa chữa: nhập vật tư", 152),
    ExtraPermission(
        "plan_create",
        "Kế hoạch: tạo kế hoạch bảo trì",
        145,
        _on(
            "add change delete",
            "planning.maintenanceplan",
            "planning.timerule",
            "planning.meterrule",
            "planning.eventrule",
        )
        | _on("add change", "workorders.workorder"),
    ),
    ExtraPermission("plan_approve", "Kế hoạch: phê duyệt, huỷ kế hoạch", 153),
    ExtraPermission(
        "task_create",
        "Hướng dẫn: tạo hướng dẫn bảo trì",
        144,
        _on("add change delete", "catalogs.task", "catalogs.taskgroup"),
    ),
    ExtraPermission(
        "meter_entry",
        "Thông số: nhập thông số tài sản",
        146,
        _on("add change delete", "meters.meter", "meters.meterreading"),
    ),
)


def role_permissions(key: str) -> frozenset[str]:
    """Mọi quyền của vai trò, gồm cả phần thừa hưởng từ vai trò dưới."""
    chain: set[str] = set()
    current: str | None = key
    while current is not None:
        chain.add(current)
        current = ROLES[current].includes
    granted = {VIEW_ALL_SITES} if "admin" in chain else set()
    for row in ACCESS:
        for action in ("view", "add", "change", "delete"):
            if chain.intersection(getattr(row, action)):
                granted |= _on(action, *row.models)
    return frozenset(granted)
