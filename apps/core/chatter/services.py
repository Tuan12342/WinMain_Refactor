from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.db.models import Model
from django.utils import timezone

from apps.core.models import Attachment, ChangeLog, Comment, Follower


def snapshot(target: Model, fields: Iterable[str]) -> dict[str, str]:
    """Giá trị hiện tại của các trường, dạng chữ để lưu vào nhật ký."""
    return {name: as_text(target, name) for name in fields}


def as_text(target: Model, name: str) -> str:
    value = getattr(target, name)
    if hasattr(value, "all"):
        return ", ".join(str(item) for item in value.all())
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Có" if value else "Không"
    if display := getattr(target, f"get_{name}_display", None):
        return str(display())
    if isinstance(value, datetime):
        return f"{timezone.localtime(value):%d-%m-%Y %H:%M}"
    return f"{value:%d-%m-%Y}" if hasattr(value, "strftime") else str(value)


def record_changes(
    target: Model, before: Mapping[str, str], after: Mapping[str, str], by: Any
) -> int:
    """Ghi các trường khác nhau giữa hai lần `snapshot`. Gọi ở tầng dịch vụ, trong transaction."""
    now = timezone.now()
    changes = [
        ChangeLog(
            content_type=ContentType.objects.get_for_model(target),
            object_id=target.pk,
            field=name,
            label=label_of(target, name),
            old_value=before.get(name, ""),
            new_value=value,
            changed_by=by,
            changed_at=now,
        )
        for name, value in after.items()
        if value != before.get(name, "")
    ]
    ChangeLog.objects.bulk_create(changes)
    return len(changes)


def log_event(target: Model, field: str, label: str, old: str, new: str, by: Any) -> None:
    """Ghi một thay đổi không nằm ở trường của chính `target`, ví dụ thêm một dòng con."""
    ChangeLog.objects.create(
        target=target, field=field, label=label, old_value=old, new_value=new, changed_by=by
    )


def delete_chatter(target: Model) -> list[str]:
    """Xoá bình luận, người theo dõi, nhật ký, file của một bản ghi sắp bị xoá.

    Trả tên các file để nơi gọi xoá sau khi transaction ghi xong. Phiếu dùng chung file với kế hoạch
    đã sinh ra nó, nên file còn bản ghi khác trỏ tới thì không trả.
    """
    mine = {
        "content_type": ContentType.objects.get_for_model(target),
        "object_id": target.pk,
    }
    names = [str(name) for name in Attachment.objects.filter(**mine).values_list("file", flat=True)]
    for model in (Attachment, Comment, Follower, ChangeLog):
        model._default_manager.filter(**mine).delete()
    shared = set(Attachment.objects.filter(file__in=names).values_list("file", flat=True))
    return [name for name in names if name not in shared]


def label_of(target: Model, name: str) -> str:
    label = str(getattr(target._meta.get_field(name), "verbose_name", name))
    return label[:1].upper() + label[1:]
