"""Dự án thuộc Site hệ thống là dự án dùng chung của cả nhà máy."""

from __future__ import annotations

import pytest
from django.core.exceptions import ValidationError

from apps.accounts.models import User
from apps.assets.models import Project, Site
from apps.workorders.services import check_project, keeps_project
from tests.factories import UserFactory, make_asset, make_site

pytestmark = pytest.mark.django_db


def shared() -> Project:
    return Project.objects.create(name="Kế hoạch tuần", site=Site.objects.get(is_system=True))


def test_shared_project_fits_every_asset_and_survives_a_move(user: User) -> None:
    mill, port = make_asset("Xưởng"), make_asset("Cảng")
    own = Project.objects.create(name="Của xưởng", site=make_site("Xưởng", mill))
    project = shared()
    check_project(project, mill)
    check_project(project, port)
    assert keeps_project(project, mill, port)
    with pytest.raises(ValidationError):
        check_project(own, port)


def test_shared_project_is_visible_to_people_with_a_site(user: User) -> None:
    make_site("Xưởng", make_asset("Xưởng"), user)
    other = Project.objects.create(name="Của cảng", site=make_site("Cảng", make_asset("Cảng")))
    project = shared()
    assert set(Project.objects.all().visible_to(user)) == {project}
    assert other not in Project.objects.filter(name__icontains="c").visible_to(user)
    # Chưa được gán Site nào thì vẫn không thấy gì.
    assert not Project.objects.all().visible_to(UserFactory.create()).exists()
