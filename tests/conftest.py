from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command

from apps.accounts.models import User

from .factories import UserFactory, grant_role


@pytest.fixture
def user(db: None) -> User:
    return UserFactory.create()


@pytest.fixture
def new_user(db: None) -> User:
    """Người dùng vừa được quản trị tạo, còn phải đổi mật khẩu."""
    return UserFactory.create(must_change_password=True)


@pytest.fixture
def roles(db: None) -> None:
    call_command("sync_roles", verbosity=0, stdout=StringIO())


@pytest.fixture
def admin(roles: None) -> User:
    """Quản trị hệ thống theo vai trò, không phải superuser."""
    return grant_role(UserFactory.create(username="quantri"), "admin")
