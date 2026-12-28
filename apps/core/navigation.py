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
    permission: str | None = None
    """Không có quyền này thì ẩn mục. Ẩn chỉ để gọn menu; view vẫn tự kiểm quyền."""
    args: tuple[str, ...] = ()
    preset: str = ""
    """Mở danh sách với bộ lọc sẵn này."""
    covers: tuple[str, ...] = ()
    """Đầu địa chỉ của các trang con nằm ngoài danh sách, ví dụ trang chi tiết."""

    @property
    def url(self) -> str:
        query = f"?view=list&preset={self.preset}" if self.preset else ""
        return reverse(self.url_name, args=self.args) + query


@dataclass(frozen=True)
class NavSection:
    label: str
    items: tuple[NavItem, ...]
    icon: str = ""


NAV_SECTIONS = (
    NavSection("", (NavItem("Bảng làm việc", "core:home"),), "layout-dashboard"),
    NavSection(
        "Yêu cầu sửa chữa",
        (
            NavItem(
                "Gửi yêu cầu",
                "repair_requests:create",
                "repair_requests.add_repairrequest",
            ),
            # Ai lập được phiếu thì giải quyết được yêu cầu.
            NavItem(
                "Giải quyết yêu cầu",
                "core:list",
                "workorders.add_workorder",
                ("repair-requests",),
                "waiting",
            ),
            NavItem(
                "Tất cả yêu cầu",
                "core:list",
                "repair_requests.view_repairrequest",
                ("repair-requests",),
                covers=("/repair-requests/", "/import/repair-requests/"),
            ),
        ),
        "message",
    ),
    NavSection(
        "Bảo trì",
        (
            NavItem(
                "Phiếu công việc",
                "core:list",
                "workorders.view_workorder",
                ("work-orders",),
                covers=("/work-orders/", "/import/work-orders/", "/reports/work-orders/"),
            ),
            NavItem(
                "Kế hoạch bảo trì",
                "core:list",
                "planning.view_maintenanceplan",
                ("maintenance-plans",),
                covers=("/maintenance-plans/",),
            ),
            NavItem(
                "Nhật ký sinh phiếu",
                "core:list",
                "planning.view_generationlog",
                ("generation-logs",),
                covers=("/maintenance-plans/logs/",),
            ),
            *(
                NavItem(label, "core:list", "workorders.view_workorder", (key,))
                for label, key in (
                    ("Phân tích công việc", "work-order-tasks"),
                    ("Phân tích vật tư", "work-order-parts"),
                    ("Lịch sử dừng máy", "downtime"),
                )
            ),
            # Người soạn hướng dẫn không vào được Cấu hình nên có lối vào ở đây.
            *(
                NavItem(label, "core:catalog_list", permission, (key,))
                for label, permission, key in (
                    ("Hướng dẫn công việc", "catalogs.change_task", "tasks"),
                    ("Nhóm công việc", "catalogs.change_taskgroup", "task-groups"),
                )
            ),
        ),
        "tool",
    ),
    NavSection(
        "Tài sản",
        (
            NavItem(
                "Tất cả tài sản",
                "core:list",
                "assets.view_asset",
                ("assets",),
                covers=("/assets/", "/import/assets/"),
            ),
            *(
                NavItem(label, "core:list", "assets.view_asset", (key,))
                for label, key in (
                    ("Cơ sở vật chất/Vị trí", "asset-locations"),
                    ("Thiết bị", "asset-equipment"),
                    ("Công cụ dụng cụ", "asset-tools"),
                    ("Phụ tùng trên thiết bị", "asset-parts"),
                    ("Lịch sử thay đổi vị trí", "asset-moves"),
                )
            ),
            NavItem(
                "Danh mục tài sản",
                "core:catalog_list",
                "assets.change_assetcategory",
                ("asset-categories",),
            ),
        ),
        "engine",
    ),
    NavSection(
        "Quản lý sử dụng",
        (
            NavItem(
                "Thông số",
                "core:list",
                "meters.view_meter",
                ("meters",),
                covers=("/meters/", "/import/meters/"),
            ),
            NavItem(
                "Lịch sử thông số",
                "core:list",
                "meters.view_meterreading",
                ("meter-readings",),
                covers=("/meters/readings/", "/import/meter-readings/"),
            ),
        ),
        "gauge",
    ),
    NavSection(
        "Kho",
        (
            NavItem("Tồn kho", "core:list", "inventory.view_stockitem", ("stock",)),
            NavItem("Nạp tồn kho", "inventory:import", "inventory.add_stockreport"),
        ),
        "package",
    ),
    NavSection(
        "Báo cáo",
        tuple(
            NavItem(label, "reports:report", "workorders.view_workorder", (key,))
            for label, key in (
                ("Việc chưa hoàn thành", "m3"),
                ("Danh sách công việc", "m4"),
                ("Việc đã hoàn thành", "m5"),
                ("Tuổi thọ thiết bị", "lifetime"),
            )
        ),
        "report",
    ),
    # Ai cũng có quyền xem danh mục để ô chọn trong form chạy được, nên ở đây hỏi quyền sửa.
    NavSection(
        "Cấu hình",
        (
            NavItem("Người dùng", "accounts:user_list", "accounts.view_user"),
            NavItem("Nhân viên", "core:catalog_list", "accounts.change_employee", ("employees",)),
            NavItem("Site", "assets:site_list", "assets.change_site"),
            NavItem("Danh mục", "core:catalog_index", CATALOG_ADMIN),
            NavItem("Cấu hình chung", "core:general_settings", "core.change_generalsetting"),
            NavItem("Nhật ký xuất file", "core:list", "core.view_exportlog", ("export-logs",)),
            NavItem("Trạng thái hệ thống", "operations:status", "accounts.change_user"),
        ),
        "settings",
    ),
)


def navigation(request: HttpRequest) -> dict[str, Any]:
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    shown = [
        (section, items)
        for section in NAV_SECTIONS
        if (items := [i for i in section.items if not i.permission or user.has_perm(i.permission)])
    ]
    # Trang con (thêm, sửa, chi tiết) sáng mục có phần địa chỉ khớp dài nhất.
    lengths = {item: matched_length(request, item) for _, items in shown for item in items}
    longest = max(lengths.values(), default=0)
    current = next((item for item, length in lengths.items() if length == longest > 0), None)
    here = next((section for section, items in shown if current in items), None)
    sections = [
        {
            "label": section.label,
            "icon": section.icon,
            "is_open": section is here,
            "items": [
                {"label": item.label, "url": item.url, "current": item is current} for item in items
            ],
        }
        for section, items in shown
    ]
    if current is None or here is None:
        return {"nav_sections": sections, "nav_current": None}
    found = {
        "section": here.label,
        "label": current.label,
        "url": current.url,
        "is_here": request.path == reverse(current.url_name, args=current.args),
    }
    return {"nav_sections": sections, "nav_current": found}


def matched_length(request: HttpRequest, item: NavItem) -> int:
    """Độ dài phần địa chỉ của mục khớp với trang đang xem; 0 là không khớp."""
    path = request.path
    found = [prefix for prefix in item.covers if path.startswith(prefix)]
    own = reverse(item.url_name, args=item.args)
    is_under = path == own if own == "/" else path.startswith(own)
    if is_under and (not item.preset or request.GET.getlist("preset") == [item.preset]):
        found.append(item.url)
    return max(map(len, found), default=0)
