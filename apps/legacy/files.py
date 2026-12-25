"""Ảnh tài sản, hình của phiếu, tài liệu. File của site cũ cũng phải qua các bước kiểm như file
người dùng tải lên."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile

from apps.assets.images import clean_image
from apps.assets.models import AssetImage
from apps.core.models import Attachment
from apps.workorders.models import WorkOrder

from .context import Context
from .people import stand_in
from .source import Row, link_id
from .tables import TARGETS
from .uploads import clean_upload

logger = logging.getLogger(__name__)

PLAN = "cmms.scheduled.maintenance"
ASSET_IMAGES = {1: "image", 2: "image2", 3: "image3", 4: "image4"}
DOCUMENT_COLUMNS = (
    ("cmms.asset", "asset_document"),
    ("cmms.work.order", "document_ids"),
    ("cmms.unusual.breakdown", "document_ids"),
    (PLAN, "schedule_document_ids"),
)
RULE_TABLES = ("cmms.schedule.trigger", "cmms.schedule.meter.reading", "cmms.schedule.event")
MAIL_FILE_OFFSET = 10**9
"""Cộng vào id của `ir.attachment` để không trùng id của `cmms.document`."""
PLAN_IMAGE_OFFSET = 2 * 10**9


def file_name(row: Row) -> str:
    return str(row.get("datas_fname") or row["name"] or "")


@dataclass
class Files:
    context: Context
    saved: list[Any] = field(default_factory=list)
    """File đã ghi ra đĩa (nơi lưu, tên), để xoá nếu transaction bị huỷ."""

    def load(self) -> None:
        self.asset_images()
        self.order_images()
        for key, (row, model, column) in self.attachments().items():
            self.attach(key, row, model, column)

    def store(self, stored: Any, upload: ContentFile[bytes]) -> None:
        stored.save(str(upload.name), upload, save=False)
        self.saved.append((stored.storage, stored.name))

    def discard(self) -> None:
        for storage, name in self.saved:
            try:
                storage.delete(name)
            except OSError:
                # Xoá tiếp các file sau, và không che lỗi đã làm huỷ lượt nạp.
                logger.exception("Không xoá được file %s", name)

    def reject(self, model: str, column: str, pk: int, name: str, error: ValidationError) -> None:
        action = f"Không nạp: {' '.join(error.messages)}"
        self.context.issues.add("File không nhận được", model, pk, column, name, action)

    def asset_images(self) -> None:
        existing = set(AssetImage.objects.values_list("asset_id", "slot"))
        for old, asset in self.context.ids("cmms.asset").items():
            for slot, column in ASSET_IMAGES.items():
                path = self.context.source.file("cmms.asset", column, old)
                if path is None or (asset, slot) in existing:
                    continue
                try:
                    file, thumbnail = clean_image(ContentFile(path.read_bytes()))
                except ValidationError as error:
                    self.reject("cmms.asset", column, old, "", error)
                    continue
                image = AssetImage(asset_id=asset, slot=slot)
                self.store(image.file, file)
                self.store(image.thumbnail, thumbnail)
                image.save()

    def order_images(self) -> None:
        for order in WorkOrder.objects.filter(legacy_id__isnull=False, image=""):
            path = self.context.source.file("cmms.work.order", "image", order.legacy_id or 0)
            if path is None:
                continue
            try:
                file, _ = clean_image(ContentFile(path.read_bytes()))
            except ValidationError as error:
                self.reject("cmms.work.order", "image", order.legacy_id or 0, "", error)
                continue
            self.store(order.image, file)
            WorkOrder.objects.filter(pk=order.pk).update(image=order.image.name)

    def attachments(self) -> dict[tuple[int, int, int], tuple[Row, str, str]]:
        """(id cũ, loại đối tượng, đối tượng) → (dòng mô tả file, bảng, cột chứa nội dung)."""
        source, found = self.context.source, {}
        documents = source.rows("cmms.document")
        for model, column in DOCUMENT_COLUMNS:
            for old, row in source.rows(model).items():
                for pk in row[column]:
                    if pk in documents and (key := self.key(pk, model, old)):
                        found[key] = documents[pk], "cmms.document", "file_document"
        for model in RULE_TABLES:
            # Web mới không có file riêng của luật: gắn vào kế hoạch của nó.
            for row in source.rows(model).values():
                plan = link_id(row["schedule_id"])
                for pk in row["rule_document_ids"]:
                    if pk in documents and (key := self.key(pk, PLAN, plan)):
                        found[key] = documents[pk], "cmms.document", "file_document"
        owners = {name for name, _ in DOCUMENT_COLUMNS}
        for pk, row in source.rows("ir.attachment").items():
            if row["res_model"] in owners and (
                key := self.key(pk + MAIL_FILE_OFFSET, row["res_model"], row["res_id"])
            ):
                found[key] = row, "ir.attachment", "datas"
        for pk, row in source.rows(PLAN).items():
            if source.file(PLAN, "schedule_image", pk) and (
                key := self.key(pk + PLAN_IMAGE_OFFSET, PLAN, pk)
            ):
                found[key] = row, PLAN, "schedule_image"
        return found

    def key(self, pk: int, model: str, old: int | None) -> tuple[int, int, int] | None:
        found = self.context.new_id(model, old)
        kind = ContentType.objects.get_for_model(TARGETS[model]).pk
        return None if found is None else (pk, kind, found)

    def attach(self, key: tuple[int, int, int], row: Row, model: str, column: str) -> None:
        old, kind, target = key
        same = {"legacy_id": old, "content_type_id": kind, "object_id": target}
        path = self.context.source.file(model, column, row["id"])
        if path is None:
            self.context.issue("Tài liệu không có file", model, row, "name", "Không nạp")
            return
        if Attachment.objects.filter(**same).exists():
            return
        name = file_name(row)
        try:
            upload = clean_upload(name, path.read_bytes())
        except ValidationError as error:
            self.reject(model, column, row["id"], name, error)
            return
        created, _, author = self.context.audit(row)
        item = Attachment(
            **same,
            name=str(upload.name),
            size=upload.size,
            uploaded_by_id=author or stand_in().pk,
            uploaded_at=created or self.context.source.exported_at,
        )
        self.store(item.file, upload)
        item.save()

    def unattached(self) -> list[int]:
        """Tài liệu không gắn với thứ gì có khối trao đổi: thuộc thư viện tài liệu, làm ở P2."""
        files = self.attachments().values()
        used = {row["id"] for row, model, _ in files if model == "cmms.document"}
        return sorted(self.context.source.rows("cmms.document").keys() - used)
