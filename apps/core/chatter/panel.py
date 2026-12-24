"""Dữ liệu của khối trao đổi: file, người theo dõi, bình luận và nhật ký trộn theo thời gian."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from itertools import groupby
from typing import Any

from apps.core.models import Attachment, ChangeLog, Comment, Follower

RECENT = 50


@dataclass(frozen=True)
class Entry:
    at: datetime
    who: Any
    body: str = ""
    changes: list[ChangeLog] = field(default_factory=list)


def build_panel(
    target: Any,
    user: Any,
    *,
    show_all: bool = False,
    comment_form: Any = None,
    attachment_form: Any = None,
) -> dict[str, Any]:
    from .views import AttachmentForm, CommentForm

    meta = target._meta
    followers = list(Follower.objects.for_object(target).select_related("user"))
    entries = history(target, user)
    can_attach = accepts_files(target) and user.has_perm(
        f"{meta.app_label}.change_{meta.model_name}"
    )
    return {
        "target": target,
        "kind": meta.model_name,
        "entries": entries if show_all else entries[:RECENT],
        "hidden_count": 0 if show_all else max(0, len(entries) - RECENT),
        "followers": followers,
        "is_following": any(follower.user_id == user.pk for follower in followers),
        "attachments": Attachment.objects.for_object(target)
        .select_related("uploaded_by")
        .order_by("-uploaded_at", "-pk"),
        "comment_form": comment_form or CommentForm(),
        "attachment_form": (attachment_form or AttachmentForm()) if can_attach else None,
    }


def accepts_files(target: Any) -> bool:
    """Bảng nào có lúc khoá tài liệu thì khai hàm `accepts_files`; không khai là luôn nhận."""
    check = getattr(target, "accepts_files", None)
    return check is None or bool(check())


def history(target: Any, user: Any) -> list[Entry]:
    """Bảng nào có nhật ký chứa tên của Site khác thì khai hàm `redact_log`."""
    redact = getattr(target, "redact_log", None)
    comments = Comment.objects.for_object(target).select_related("author")
    entries = [Entry(item.created_at, item.author, body=item.body) for item in comments]
    logs = ChangeLog.objects.for_object(target).select_related("changed_by")
    ordered = list(logs.order_by("changed_at", "changed_by", "pk"))
    if redact is not None:
        redact(ordered, user)
    for (at, _), rows in groupby(
        ordered,
        key=lambda row: (row.changed_at, row.changed_by_id),
    ):
        changes = list(rows)
        entries.append(Entry(at, changes[0].changed_by, changes=changes))
    return sorted(entries, key=lambda entry: entry.at, reverse=True)
