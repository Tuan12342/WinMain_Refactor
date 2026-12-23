"""Ai thấy dữ liệu nào. Mọi màn hình dùng các hàm ở đây, không viết lọc Site riêng."""

from __future__ import annotations

from functools import reduce
from operator import or_
from typing import TYPE_CHECKING, Any, ClassVar, Self

from django.db.models import Model, Q, QuerySet

from apps.accounts.roles import VIEW_ALL_SITES

if TYPE_CHECKING:
    from django.contrib.auth.models import AnonymousUser

    from apps.accounts.models import User

    from .models import Asset


def sees_all_sites(user: User | AnonymousUser) -> bool:
    return user.is_active and user.has_perm(VIEW_ALL_SITES)


def site_root_paths(user: User | AnonymousUser) -> list[str]:
    """Đường dẫn gốc của các Site được gán. Site chưa có gốc thì không cho thêm quyền xem gì."""
    from .models import Site

    if not user.is_active:
        return []
    paths = Site.objects.filter(users=user.pk, root__isnull=False).values_list(
        "root__path", flat=True
    )
    kept: list[str] = []
    for path in sorted(set(paths)):
        # Gốc nằm trong một gốc khác thì thừa.
        if not kept or not path.startswith(kept[-1]):
            kept.append(path)
    return kept


class SiteScopedQuerySet[M: Model](QuerySet[M]):
    """QuerySet của bảng có gắn tài sản. Bảng nối tới tài sản bằng tên khác thì đổi `asset_path`."""

    asset_path: ClassVar[str] = "asset"

    def visible_to(self, user: User | AnonymousUser) -> Self:
        if sees_all_sites(user):
            return self.all()
        paths = site_root_paths(user)
        if not paths:
            # Q() rỗng nghĩa là không lọc gì, tức là cho xem hết.
            return self.none()
        lookup = f"{self.asset_path}__path__startswith" if self.asset_path else "path__startswith"
        conditions: list[Q] = [Q(**{lookup: path}) for path in paths]
        return self.filter(reduce(or_, conditions))


def visible_assets(user: User | AnonymousUser) -> QuerySet[Asset]:
    from .models import Asset

    assets: Any = Asset.objects.all()
    visible: QuerySet[Asset] = assets.visible_to(user)
    return visible
