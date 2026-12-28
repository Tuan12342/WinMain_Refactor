"""Menu bên trái. Phase nào có màn hình mới thì thêm mục ở đây."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.http import HttpRequest
from django.urls import reverse

from apps.core.crud.definition import CATALOG_ADMIN


@dataclass(frozen=True)
class NavItem:
    label: str
    url_name: str
    icon: str
    permission: str | None = None
    """Không có quyền này thì ẩn mục. Ẩn chỉ để gọn menu; view vẫn tự kiểm quyền."""
    args: tuple[str, ...] = ()
    preset: str = ""
    """Mở danh sách với bộ lọc sẵn này."""


@dataclass(frozen=True)
class NavSection:
    label: str
    items: tuple[NavItem, ...]


NAV_SECTIONS = (
    NavSection("", (NavItem("Bảng làm việc", "core:home", "layout-dashboard"),)),
    NavSection(
        "Yêu cầu sửa chữa",
        (
            NavItem(
                "Gửi yêu cầu",
                "repair_requests:create",
                "message",
                "repair_requests.add_repairrequest",
            ),
            # Ai lập được phiếu thì giải quyết được yêu cầu.
            NavItem(
                "Giải quyết yêu cầu",
                "core:list",
                "circle-check",
                "workorders.add_workorder",
                ("repair-requests",),
                "waiting",
            ),
            NavItem(
                "Tất cả yêu cầu",
                "core:list",
                "list-details",
                "repair_requests.view_repairrequest",
                ("repair-requests",),
            ),
        ),
    ),
    NavSection(
        "Bảo trì",
        (
            *(
                NavItem(
                    label, "core:list", icon, "workorders.view_workorder", ("work-orders",), preset
                )
                for label, icon, preset in (
                    ("Tất cả phiếu", "clipboard-list", ""),
                    ("Của tôi", "user-check", "mine"),
                    ("Chưa hoàn thành", "tool", "unfinished"),
                    ("Đã hoàn thành", "clipboard-check", "finished"),
                    ("Quá hạn", "clock", "overdue"),
                    ("Theo ngày", "calendar", "today"),
                )
            ),
            NavItem(
                "Kế hoạch bảo trì",
                "core:list",
                "refresh",
                "planning.view_maintenanceplan",
                ("maintenance-plans",),
            ),
            NavItem(
                "Nhật ký sinh phiếu",
                "core:list",
                "history",
                "planning.view_generationlog",
                ("generation-logs",),
            ),
            *(
                NavItem(label, "core:list", icon, "workorders.view_workorder", (key,))
                for label, icon, key in (
                    ("Phân tích công việc", "chart-bar", "work-order-tasks"),
                    ("Phân tích vật tư", "package", "work-order-parts"),
                    ("Lịch sử dừng máy", "alert-circle", "downtime"),
                )
            ),
            # Người soạn hướng dẫn không vào được Cấu hình nên có lối vào ở đây.
            *(
                NavItem(label, "core:catalog_list", icon, permission, (key,))
                for label, icon, permission, key in (
                    ("Hướng dẫn công việc", "list-details", "catalogs.change_task", "tasks"),
                    ("Nhóm công việc", "components", "catalogs.change_taskgroup", "task-groups"),
                )
            ),
        ),
    ),
    NavSection(
        "Tài sản",
        (
            *(
                NavItem(label, "core:list", icon, "assets.view_asset", (key,))
                for label, icon, key in (
                    ("Tất cả tài sản", "list", "assets"),
                    ("Cơ sở vật chất/Vị trí", "map-pin", "asset-locations"),
                    ("Thiết bị", "engine", "asset-equipment"),
                    ("Công cụ dụng cụ", "tools", "asset-tools"),
                    ("Phụ tùng trên thiết bị", "components", "asset-parts"),
                    ("Lịch sử thay đổi vị trí", "arrows-move", "asset-moves"),
                )
            ),
            NavItem(
                "Danh mục tài sản",
                "core:catalog_list",
                "sitemap",
                "assets.change_assetcategory",
                ("asset-categories",),
            ),
        ),
    ),
    NavSection(
        "Quản lý sử dụng",
        (
            NavItem("Thông số", "core:list", "gauge", "meters.view_meter", ("meters",)),
            NavItem(
                "Lịch sử thông số",
                "core:list",
                "history",
                "meters.view_meterreading",
                ("meter-readings",),
            ),
        ),
    ),
    NavSection(
        "Kho",
        (
            NavItem("Tồn kho", "core:list", "package", "inventory.view_stockitem", ("stock",)),
            NavItem("Nạp tồn kho", "inventory:import", "download", "inventory.add_stockreport"),
        ),
    ),
    NavSection(
        "Báo cáo",
        tuple(
            NavItem(label, "reports:report", icon, "workorders.view_workorder", (key,))
            for label, icon, key in (
                ("Việc chưa hoàn thành", "report", "m3"),
                ("Danh sách công việc", "clipboard-list", "m4"),
                ("Việc đã hoàn thành", "clipboard-check", "m5"),
                ("Tuổi thọ thiết bị", "engine", "lifetime"),
            )
        ),
    ),
    # Ai cũng có quyền xem danh mục để ô chọn trong form chạy được, nên ở đây hỏi quyền sửa.
    NavSection(
        "Cấu hình",
        (
            NavItem("Người dùng", "accounts:user_list", "users", "accounts.view_user"),
            NavItem(
                "Nhân viên",
                "core:catalog_list",
                "id-badge-2",
                "accounts.change_employee",
                ("employees",),
            ),
            NavItem("Site", "assets:site_list", "sitemap", "assets.change_site"),
            NavItem("Danh mục", "core:catalog_index", "list-details", CATALOG_ADMIN),
            NavItem(
                "Cấu hình chung", "core:general_settings", "settings", "core.change_generalsetting"
            ),
            NavItem(
                "Nhật ký xuất file",
                "core:list",
                "download",
                "core.view_exportlog",
                ("export-logs",),
            ),
            NavItem("Trạng thái hệ thống", "operations:status", "gauge", "accounts.change_user"),
        ),
    ),
)


def navigation(request: HttpRequest) -> dict[str, Any]:
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    sections = []
    links = []
    for section in NAV_SECTIONS:
        items = [
            {
                "label": item.label,
                "icon": item.icon,
                "url": reverse(item.url_name, args=item.args)
                + (f"?view=list&preset={item.preset}" if item.preset else ""),
                "current": False,
            }
            for item in section.items
            if item.permission is None or user.has_perm(item.permission)
        ]
        if items:
            sections.append({"label": section.label, "items": items})
            links += items
    # Trang con (thêm, sửa) sáng mục có địa chỉ khớp dài nhất.
    matches = [link for link in links if is_current(request, str(link["url"]))]
    if matches:
        max(matches, key=lambda link: len(str(link["url"])))["current"] = True
    return {"nav_sections": sections}


def is_current(request: HttpRequest, url: str) -> bool:
    path, _, query = url.partition("?")
    if not is_under(request.path, path):
        return False
    return not query or request.GET.getlist("preset") == [query.rpartition("=")[2]]


def is_under(path: str, url: str) -> bool:
    return path == url if url == "/" else path.startswith(url)
