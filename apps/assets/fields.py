"""Ô chọn bản ghi có phạm vi Site.

Lọc danh sách hiện ra là chưa đủ: người dùng sửa được thân request. Hai field dưới đây kiểm id gửi
lên bằng chính queryset đã lọc. Chưa gọi `scope_to` thì không có lựa chọn nào hợp lệ.
"""

from __future__ import annotations

from typing import Any

from django import forms


def replace_visible(related: Any, chosen: Any, user: Any) -> None:
    """Thay danh sách liên kết nhưng giữ những liên kết `user` không thấy, vì họ không chọn được."""
    hidden = related.exclude(pk__in=related.all().visible_to(user))
    related.set([*hidden, *chosen])


class _ScopedChoices:
    queryset: Any

    def __init__(self, queryset: Any, **kwargs: Any) -> None:
        self.unscoped = queryset
        super().__init__(queryset.none(), **kwargs)  # type: ignore[call-arg]

    def scope_to(self, user: Any) -> None:
        self.queryset = self.unscoped.visible_to(user)


class ScopedModelChoiceField(_ScopedChoices, forms.ModelChoiceField):  # type: ignore[type-arg]
    pass


class ScopedModelMultipleChoiceField(
    _ScopedChoices,
    forms.ModelMultipleChoiceField,  # type: ignore[type-arg]
):
    pass


class CategoryChoiceField(forms.ModelChoiceField):  # type: ignore[type-arg]
    """Danh mục tài sản, thụt vào theo cấp."""

    def label_from_instance(self, obj: Any) -> str:
        return str(obj.indented_name)
