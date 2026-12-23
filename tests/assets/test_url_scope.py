from __future__ import annotations

import pytest

from apps.core.scope import Scope
from tests.urls import PATTERNS, all_view_names

# Trang không đọc dữ liệu nghiệp vụ. Trang nào bắt đầu hiện dữ liệu thì bỏ khỏi đây và khai scope.
NO_DATA = {
    "core:home",
    "core:healthz",
    "core:catalog_index",
    "accounts:login",
    "accounts:logout",
    "accounts:password_change",
}
WITH_DATA = [name for name in all_view_names() if name not in NO_DATA]


@pytest.mark.fr("FR-001")
@pytest.mark.parametrize("name", WITH_DATA)
def test_view_declares_scope(name: str) -> None:
    callback = PATTERNS[name].callback
    view = getattr(callback, "view_class", callback)
    assert isinstance(getattr(view, "scope", None), Scope), (
        f"{name}: khai báo scope = Scope.SITE (qua ScopedDetailMixin) hoặc Scope.GLOBAL"
    )
