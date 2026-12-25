"""Trao đổi của site cũ: bình luận, nhật ký thay đổi, người theo dõi."""

from __future__ import annotations

import re
from collections.abc import Iterator
from functools import cached_property
from html.parser import HTMLParser
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from apps.core.models import ChangeLog, Comment, Follower

from .columns import moment
from .context import Context
from .loader import BATCH, upsert
from .people import stand_in
from .source import Row, link_id
from .tables import TARGETS

IMPORT_NOTE = "legacy_import"
"""`ChangeLog.field` của giá trị gốc mà lệnh nạp không lưu được vào cột của nó."""
SYSTEM_NOTE = "Hệ thống"
FIELDS = {"tài sản": "asset", "dự án": "project"}
"""Nhãn cũ → tên trường mới. `redact_log` che tên của Site khác theo tên trường."""
CHANGE = re.compile(r"^\W*(?P<label>[^:]{1,120}?)\s*:\s*(?P<values>.*)$", re.DOTALL)


class _Reader(HTMLParser):
    """Lấy chữ; mỗi khối là một dòng, dòng có nhãn đậm là một trường đổi giá trị."""

    BLOCKS = frozenset({"p", "div", "br", "li", "tr", "ul", "h1", "h2", "h3"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines = [""]
        self.bold: set[int] = set()

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in self.BLOCKS:
            self.lines.append("")
        elif tag == "b":
            self.bold.add(len(self.lines) - 1)

    def handle_endtag(self, tag: str) -> None:
        if tag in self.BLOCKS:
            self.lines.append("")

    def handle_data(self, data: str) -> None:
        self.lines[-1] += data


def read_body(body: Any) -> tuple[str, list[tuple[str, str, str]]]:
    """(chữ thường, các thay đổi). Thay đổi là (nhãn, giá trị cũ, giá trị mới)."""
    reader = _Reader()
    reader.feed(str(body or ""))
    reader.close()
    changes, text = [], []
    for number, raw in enumerate(reader.lines):
        line = " ".join(raw.split())
        match = CHANGE.match(line) if number in reader.bold else None
        if match:
            old, arrow, new = match["values"].partition("→")
            if arrow:
                changes.append((match["label"], old.strip(), new.strip()))
            else:
                changes.append((match["label"], "", old.strip()))
        elif line:
            text.append(line)
    return "\n".join(text), changes


def split(row: Row) -> tuple[str, list[tuple[str, str, str]]]:
    """Nội dung bình luận (trống nếu không phải bình luận) và các dòng nhật ký của tin nhắn."""
    text, changes = read_body(row["body"])
    if row["type"] in {"comment", "email"}:
        body = "\n".join(filter(None, (str(row["subject"] or "").strip(), text)))
        lines = [f"{label}: {old} → {new}" for label, old, new in changes]
        return "\n".join(filter(None, (body, *lines))) or "(không có nội dung)", []
    if not changes:
        changes = [(SYSTEM_NOTE, "", text or str(row["subject"] or "").strip())]
    return "", list(unique_labels(changes))


def field_of(label: str) -> str:
    """Nhãn lặp lại trong một tin nhắn có số thứ tự ở cuối."""
    return FIELDS.get(re.sub(r" \(\d+\)$", "", label).casefold(), "legacy")


def unique_labels(changes: list[tuple[str, str, str]]) -> Iterator[tuple[str, str, str]]:
    seen: dict[str, int] = {}
    for label, old, new in changes:
        seen[label] = number = seen.get(label, 0) + 1
        yield (label if number == 1 else f"{label} ({number})"), old, new


class Messages:
    def __init__(self, context: Context) -> None:
        self.context = context
        users = context.ids("res.users")
        links = context.source.user_of_partner.items()
        self.user_of = {partner: users[user] for partner, user in links if user in users}

    def place(self, model: str, old: int) -> dict[str, Any]:
        kind = ContentType.objects.get_for_model(TARGETS[model])
        return {"content_type_id": kind.pk, "object_id": self.context.ids(model)[old]}

    def load(self) -> None:
        comments, logs = [], []
        for pk, row in self.context.source.rows("mail.message").items():
            place = self.place(row["model"], row["res_id"])
            author = self.user_of.get(link_id(row["author_id"]) or 0)
            at = moment(row["date"]) or self.context.source.exported_at
            body, changes = split(row)
            if body:
                comments.append(
                    Comment(
                        legacy_id=pk,
                        body=body,
                        created_at=at,
                        author_id=author or self.stand_in,
                        **place,
                    )
                )
            for label, old, new in changes:
                logs.append(
                    ChangeLog(
                        legacy_id=pk,
                        field=field_of(label),
                        label=label,
                        old_value=old,
                        new_value=new,
                        changed_by_id=author,
                        changed_at=at,
                        **place,
                    )
                )
        target = ["content_type", "object_id"]
        upsert(Comment, comments, [*target, "body", "author", "created_at"], ["legacy_id"])
        columns = [*target, "field", "old_value", "new_value", "changed_by", "changed_at"]
        upsert(ChangeLog, logs, columns, ["legacy_id", "label"])

    @cached_property
    def stand_in(self) -> int:
        return int(stand_in().pk)

    def followers(self) -> dict[tuple[int, int, int], int]:
        """(loại, bản ghi, người) → id cũ. Danh bạ không gắn với người dùng thì không theo dõi
        được ở web mới."""
        found = {}
        for pk, row in self.context.source.rows("mail.followers").items():
            user = self.user_of.get(link_id(row["partner_id"]) or 0)
            if user is None:
                action = "Bỏ: không phải người dùng"
                self.context.issue("Người theo dõi", "mail.followers", row, "partner_id", action)
                continue
            place = self.place(row["res_model"], row["res_id"])
            found[place["content_type_id"], place["object_id"], user] = pk
        return found

    def load_followers(self) -> None:
        wanted = self.followers()
        for kind, target, user in set(
            Follower.objects.values_list("content_type_id", "object_id", "user_id")
        ) - set(wanted):
            # Đã thôi theo dõi ở site cũ từ lần nạp trước.
            Follower.objects.filter(content_type_id=kind, object_id=target, user_id=user).delete()
        Follower.objects.bulk_create(
            (
                Follower(content_type_id=kind, object_id=target, user_id=user)
                for kind, target, user in wanted
            ),
            batch_size=BATCH,
            ignore_conflicts=True,
        )

    def load_notes(self) -> None:
        """Ghi lại từ đầu mỗi lần nạp: các dòng này không có id ở site cũ."""
        ChangeLog.objects.filter(field=IMPORT_NOTE).delete()
        now = timezone.now()
        ChangeLog.objects.bulk_create(
            ChangeLog(
                field=IMPORT_NOTE,
                label=f"{note.label} (site cũ, đứng trước ngày bắt đầu)",
                old_value=f"{timezone.localtime(note.original):%d-%m-%Y %H:%M}",
                changed_at=now,
                **self.place(note.model, note.legacy_id),
            )
            for note in self.context.notes
        )
