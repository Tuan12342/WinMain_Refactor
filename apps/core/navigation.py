"""Menu bên trái. Phase nào có màn hình mới thì thêm mục ở đây."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.http import HttpRequest
from django.urls import reverse


@dataclass(frozen=True)
class NavItem:
    label: str
    url_name: str
    icon: str
    permission: str | None = None
    """Không có quyền này thì ẩn mục. Ẩn chỉ để gọn menu; view vẫn tự kiểm quyền."""
    args: tuple[str, ...] = ()


@dataclass(frozen=True)
class NavSection:
    label: str
    items: tuple[NavItem, ...]


NAV_SECTIONS = (
    NavSection("", (NavItem("Bảng làm việc", "core:home", "layout-dashboard"),)),
    NavSection(
        "Cấu hình",
        (
            NavItem("Người dùng", "accounts:user_list", "users", "accounts.view_user"),
            NavItem(
                "Nhân viên",
                "core:catalog_list",
                "id-badge-2",
                "accounts.view_employee",
                ("employees",),
            ),
            NavItem("Site", "assets:site_list", "sitemap", "assets.view_site"),
            # Ai xem được danh mục nào thì cũng xem được danh mục trạng thái phiếu.
            NavItem(
                "Danh mục", "core:catalog_index", "list-details", "catalogs.view_workorderstatus"
            ),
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
                "url": reverse(item.url_name, args=item.args),
                "current": False,
            }
            for item in section.items
            if item.permission is None or user.has_perm(item.permission)
        ]
        if items:
            sections.append({"label": section.label, "items": items})
            links += items
    # Trang con (thêm, sửa) sáng mục có địa chỉ khớp dài nhất.
    matches = [link for link in links if is_under(request.path, str(link["url"]))]
    if matches:
        max(matches, key=lambda link: len(str(link["url"])))["current"] = True
    return {"nav_sections": sections}


def is_under(path: str, url: str) -> bool:
    return path == url if url == "/" else path.startswith(url)
