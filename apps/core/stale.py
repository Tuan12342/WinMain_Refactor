"""Lưu lại sau khi người khác vừa sửa cùng bản ghi.

Trang gửi kèm giá trị ban đầu của từng ô, để phân biệt ô người dùng thật sự sửa với ô chỉ mang giá
trị cũ. Ô chỉ mang giá trị cũ phải lấy dữ liệu mới, nếu không lần lưu kế tiếp xoá mất phần người kia
vừa sửa.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from django import forms
from django.http import QueryDict

from apps.core.chatter.services import as_text

FIELD = "original"


def original_values(form: Any) -> str:
    """Giá trị đang lưu của mọi ô, viết đúng như trình duyệt sẽ gửi lên. Đặt vào ô ẩn `original`."""
    return json.dumps(_stored(form)) if form is not None else ""


def merge_stale(data: QueryDict, current: Any) -> tuple[QueryDict, list[str]]:
    """Ghép dữ liệu vừa gửi với `current`, form chưa nhập gì của bản đang lưu.

    Trả dữ liệu đã ghép và mô tả các ô mà cả hai người cùng sửa.
    """
    merged = data.copy()
    if current is None:  # người lưu vừa bị thu quyền sửa
        return merged, []
    try:
        original = json.loads(data.get(FIELD, ""))
    except (ValueError, RecursionError):
        original = None
    if not isinstance(original, dict):
        return merged, []
    clashes = []
    for name, theirs in _stored(current).items():
        if name not in original:
            # Ô vừa mở khoá, người này chưa từng thấy: giữ giá trị đang lưu.
            merged.setlist(name, theirs)
            continue
        field = current.fields[name]
        base = _plain(original[name])
        mine = _plain(field.widget.value_from_datadict(data, {}, name))
        if mine == base:
            merged.setlist(name, theirs)
        elif theirs not in (base, mine):
            clashes.append(_describe(current, name))
    return merged, clashes


def merged_form(make_form: Callable[..., Any], data: QueryDict) -> Any:
    """Form sửa, trong đó ô người dùng không đụng tới lấy theo bản đang lưu.

    Gọi khi đang giữ khoá. Hai người cùng sửa một ô thì form báo lỗi, chưa lưu.
    """
    merged, clashes = merge_stale(data, make_form())
    form = make_form(merged)
    if form.is_valid() and clashes:
        form.add_error(
            None, f"Người khác cũng vừa sửa: {'; '.join(clashes)}. Kiểm lại các ô này rồi lưu."
        )
    return form


def locked_meanwhile(data: QueryDict, form_class: Any, open_names: set[str]) -> list[str]:
    """Nhãn các ô người dùng đã sửa nhưng nay không còn trên form."""
    try:
        original = json.loads(data.get(FIELD, ""))
    except (ValueError, RecursionError):
        return []
    if not isinstance(original, dict):
        return []
    return [
        str(field.label)
        for name, field in form_class.base_fields.items()
        if name in original
        and name not in open_names
        and _plain(field.widget.value_from_datadict(data, {}, name)) != _plain(original[name])
    ]


def stale_message(start: str, form: Any, clashes: list[str]) -> str:
    """Câu báo cho người lưu sau: ô nào là của họ, ô nào hai người cùng sửa."""
    if not form.changed_data:
        return start
    labels = ", ".join(str(form.fields[name].label) for name in form.changed_data)
    text = (
        f"{start} Dữ liệu bạn đang nhập còn nguyên và khác bản đang lưu ở: {labels}. "
        "Kiểm lại các ô này rồi lưu, hoặc tải lại trang để lấy bản mới."
    )
    if clashes:
        text += f" Người kia cũng vừa sửa: {'; '.join(clashes)}."
    return text


def _describe(form: Any, name: str) -> str:
    field = form.fields[name]
    if isinstance(field, forms.ModelMultipleChoiceField):
        # Danh sách có thể gồm bản ghi mà người này không được thấy.
        return str(field.label)
    return f"{field.label} (đang lưu: “{as_text(form.instance, name) or 'để trống'}”)"


def _stored(form: Any) -> dict[str, list[str]]:
    values = {}
    for name, field in form.fields.items():
        if field.widget.needs_multipart_form:
            continue
        value = field.prepare_value(form.get_initial_for_field(field, name))
        if not isinstance(field.widget, forms.CheckboxInput):
            value = field.widget.format_value(value)
        values[name] = _plain(value)
    return values


def _plain(value: Any) -> list[str]:
    """Danh sách chữ, bỏ ô trống. Ô đánh dấu: `["on"]` hoặc rỗng, như trình duyệt gửi."""
    if value is None or value is False:
        return []
    if value is True:
        return ["on"]
    items = value if isinstance(value, list | tuple | set) else [value]
    texts = [str(item).replace("\r\n", "\n").strip() for item in items]
    return sorted(text for text in texts if text)
