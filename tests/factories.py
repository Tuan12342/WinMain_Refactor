from __future__ import annotations

from typing import Any

import factory
import factory.django
from django.contrib.auth.models import Group

from apps.accounts.models import User
from apps.accounts.roles import ROLES
from apps.assets.models import Asset, AssetCategory, AssetClass, Site
from apps.assets.services import create_asset

PASSWORD = "Bao-Tri-2026!"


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
