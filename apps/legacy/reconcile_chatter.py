"""Đối chiếu bình luận, nhật ký, người theo dõi và file."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile

from apps.assets.images import clean_image
from apps.assets.models import Asset
from apps.core.models import Attachment, ChangeLog, Comment, Follower
from apps.workorders.models import WorkOrder

from .checks import Check, compare, compare_sets
from .columns import moment
from .context import Context
from .files import ASSET_IMAGES, Files, file_name
from .messages import Messages, split
from .source import link_id
from .uploads import clean_upload


def check_messages(context: Context) -> list[Check]:
    messages = Messages(context)
    comments: dict[int, Any] = {}
    logs: dict[tuple[int, str], Any] = {}
    for pk, row in context.source.rows("mail.message").items():
        at = moment(row["date"]) or context.source.exported_at
        place = messages.place(row["model"], row["res_id"])
        author = messages.user_of.get(link_id(row["author_id"]) or 0)
        body, changes = split(row)
        if body:
            comments[pk] = place | {
                "body": body,
                "created_at": at,
                "author_id": author or messages.stand_in,
            }
        for label, old, new in changes:
            values = {"old_value": old, "new_value": new, "changed_by_id": author}
            logs[pk, label] = place | values | {"changed_at": at}
    names = ["content_type_id", "object_id", "body", "created_at", "author_id"]
    found = Comment.objects.filter(legacy_id__isnull=False).values("legacy_id", *names)
    kept = {row.pop("legacy_id"): row for row in found}
    names = ["content_type_id", "object_id", "old_value", "new_value", "changed_by_id"]
    rows = ChangeLog.objects.filter(legacy_id__isnull=False)
    changes_found = {
        (row.pop("legacy_id"), row.pop("label")): row
        for row in rows.values("legacy_id", "label", "changed_at", *names)
    }
    people = set(Follower.objects.values_list("content_type_id", "object_id", "user_id"))
    return [
        compare("mail.message → bình luận", comments, kept),
        compare("mail.message → nhật ký", logs, changes_found),
        compare_sets("mail.followers", set(messages.followers()), people),
    ]


def check_files(context: Context) -> list[Check]:
    source = context.source
    kept = Attachment.objects.filter(legacy_id__isnull=False)
    found = {
        (old, kind, pk): size
        for old, kind, pk, size in kept.values_list(
            "legacy_id", "content_type", "object_id", "size"
        )
    }
    wanted = {}
    for key, (row, model, column) in Files(context).attachments().items():
        path = source.file(model, column, row["id"])
        if path and (key in found or accepted(path, partial(clean_upload, file_name(row)))):
            wanted[key] = path.stat().st_size
    pictures = Asset.objects.filter(legacy_id__isnull=False, images__isnull=False)
    drawn = WorkOrder.objects.filter(legacy_id__isnull=False).exclude(image="")
    asset_images = set(pictures.values_list("legacy_id", "images__slot"))
    order_images = set(drawn.values_list("legacy_id", flat=True))
    expected_assets = {
        (pk, slot)
        for pk in source.rows("cmms.asset")
        for slot, column in ASSET_IMAGES.items()
        if (path := source.file("cmms.asset", column, pk))
        and ((pk, slot) in asset_images or accepted(path, draw))
    }
    expected_orders = {
        pk
        for pk in source.rows("cmms.work.order")
        if (path := source.file("cmms.work.order", "image", pk))
        and (pk in order_images or accepted(path, draw))
    }
    return [
        compare("Tài liệu, file đính kèm", wanted, found),
        compare_sets("Ảnh tài sản", expected_assets, asset_images),
        compare_sets("Ảnh phiếu", expected_orders, order_images),
    ]


def draw(data: bytes) -> Any:
    return clean_image(ContentFile(data))


def accepted(path: Path, clean: Callable[[bytes], Any]) -> bool:
    """File thiếu trong DB chỉ được bỏ qua nếu web mới thật sự không nhận nó."""
    try:
        clean(path.read_bytes())
    except ValidationError:
        return False
    return True
