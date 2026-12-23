"""Test cách ly Site dùng chung. Mọi phase có bảng hoặc màn hình gắn tài sản đều dùng lại.

- Bảng mới gắn tài sản, kể cả gián tiếp qua bảng khác: thêm một dòng vào ISOLATED_MODELS.
- Màn hình mới: gọi `assert_url_isolated`.
- Form mới có ô chọn bản ghi theo Site: gọi `assert_form_rejects_foreign_ids`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django import forms
from django.db.models import Model
from django.test import Client

from apps.accounts.models import User
from apps.assets.fields import ScopedModelChoiceField, ScopedModelMultipleChoiceField
from apps.assets.models import (
    Asset,
    AssetCategory,
    AssetStatus,
    ImportanceLevel,
    LocationCode,
    Project,
    Site,
)

from .factories import UserFactory, make_asset, make_site


@dataclass(frozen=True)
class TwoSites:
    """Hai Site tách rời, mỗi Site một người."""

    site_a: Site
    site_b: Site
    user_a: User
    user_b: User


def make_two_sites() -> TwoSites:
    user_a, user_b = UserFactory.create(), UserFactory.create()
    site_a = make_site("Site A", make_asset("Xưởng A"), user_a)
    site_b = make_site("Site B", make_asset("Xưởng B"), user_b)
    return TwoSites(site_a, site_b, user_a, user_b)


# Cách tạo một bản ghi thuộc Site cho trước, theo từng bảng.
ISOLATED_MODELS: dict[type[Model], Callable[[Site], Model]] = {
    Asset: lambda site: make_asset("Máy", site.root),
    Site: lambda site: site,
    Project: lambda site: Project.objects.create(name="Dự án", site=site),
}


# Dữ liệu chung, ai có quyền cũng thấy. Bảng mới phải nằm ở một trong ba chỗ này.
GLOBAL_APPS = {"accounts", "catalogs"}
GLOBAL_MODELS: set[type[Model]] = {
    AssetCategory,
    AssetStatus,
    ImportanceLevel,
    LocationCode,
}


def assert_model_isolated(model: type[Model], sites: TwoSites) -> None:
    make = ISOLATED_MODELS[model]
    own, foreign = make(sites.site_a), make(sites.site_b)
    manager: Any = model._default_manager
    visible = set(manager.all().visible_to(sites.user_a))
    assert own in visible
    assert foreign not in visible
    outsider = UserFactory.create()
    assert not manager.all().visible_to(outsider).exists()


def assert_url_isolated(client: Client, user: User, own_url: str, foreign_url: str) -> None:
    """Mở được của mình; của Site khác thì 404 cho cả GET lẫn POST."""
    client.force_login(user)
    assert client.get(own_url).status_code == 200
    assert client.get(foreign_url).status_code == 404
    assert client.post(foreign_url, {}).status_code == 404


def assert_form_rejects_foreign_ids(
    make_form: Callable[[dict[str, Any]], forms.BaseForm],
    foreign: dict[type[Model], Model],
) -> None:
    """Gửi id của Site khác vào từng ô chọn có phạm vi; ô nào cũng phải báo lỗi."""
    scoped = {
        name: field
        for name, field in make_form({}).fields.items()
        if isinstance(field, ScopedModelChoiceField | ScopedModelMultipleChoiceField)
    }
    assert scoped, "form không có ô chọn nào có phạm vi"
    for name, field in scoped.items():
        pk = str(foreign[field.queryset.model].pk)
        value = [pk] if isinstance(field, ScopedModelMultipleChoiceField) else pk
        assert name in make_form({name: value}).errors, name
