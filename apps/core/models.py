from __future__ import annotations

from pathlib import PurePath
from typing import Any
from uuid import uuid4

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .chatter.scoping import ChatterQuerySet, ExportLogQuerySet, SavedFilterQuerySet


def legacy_key(**options: Any) -> Any:
    """Id của bản ghi ở site cũ; nhờ nó mà nạp lại dữ liệu cũ thì cập nhật chứ không nhân đôi."""
    return models.PositiveBigIntegerField(
        "id ở site cũ", null=True, blank=True, editable=False, **options
    )


class AuditedModel(models.Model):
    """Phần chung của mọi bảng nghiệp vụ: mã ở site cũ, ai tạo, ai sửa."""

    legacy_id = legacy_key(unique=True)
    created_at = models.DateTimeField("ngày tạo", auto_now_add=True)
    updated_at = models.DateTimeField("ngày sửa", auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        models.SET_NULL,
        null=True,
        editable=False,
        related_name="+",
        verbose_name="người tạo",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        models.SET_NULL,
        null=True,
        editable=False,
        related_name="+",
        verbose_name="người sửa",
    )

    class Meta:
        abstract = True


class GeneralSetting(AuditedModel):
    """Cấu hình chung, đúng một dòng. Đọc bằng `GeneralSetting.current()`."""

    ONLY_ID = 1

    class TimeUnit(models.TextChoices):
        HOURS = "hours", "Giờ"
        MINUTES = "minutes", "Phút"

    unit_of_time = models.CharField(
        "đơn vị thời gian dừng máy, thời gian thực hiện",
        max_length=8,
        choices=TimeUnit,
        default=TimeUnit.HOURS,
    )
    send_mail = models.BooleanField(
        "gửi email thông báo của phiếu",
        default=False,
        help_text="Gửi khi phiếu đổi trạng thái và khi bấm nút Gửi email thông báo.",
    )
    generation_enabled = models.BooleanField(
        "tự sinh phiếu từ kế hoạch",
        default=True,
        help_text="Công tắc chung của mọi luật thời gian, thông số và sự kiện.",
    )

    class Meta:
        verbose_name = "cấu hình chung"
        verbose_name_plural = "cấu hình chung"
        constraints = [
            models.CheckConstraint(condition=Q(pk=1), name="general_setting_single_row"),
        ]

    def __str__(self) -> str:
        return "Cấu hình chung"

    @classmethod
    def current(cls) -> GeneralSetting:
        """Chưa ai lưu lần nào thì trả giá trị mặc định."""
        return cls.objects.filter(pk=cls.ONLY_ID).first() or cls(pk=cls.ONLY_ID)


class DocumentCounter(models.Model):
    """Số cuối cùng đã cấp của từng loại chứng từ. Chỉ ghi qua `numbering.next_number`."""

    key = models.CharField("loại", max_length=32, unique=True)
    last_value = models.PositiveBigIntegerField("số cuối", default=0)

    class Meta:
        verbose_name = "bộ đếm"
        verbose_name_plural = "bộ đếm"

    def __str__(self) -> str:
        return f"{self.key}: {self.last_value}"


class SavedFilter(models.Model):
    """Bộ lọc của riêng một người. `params` được kiểm lại mỗi lần mở, nên không cần tin nó.

    Bộ lọc được ghim là một ô trên Bảng làm việc; ghim, bỏ ghim, sắp xếp qua `dashboard.py`.
    """

    class Display(models.TextChoices):
        LIST = "list", "Danh sách rút gọn"
        COUNT = "count", "Số đếm"
        CHART = "chart", "Biểu đồ"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, models.CASCADE, related_name="saved_filters")
    list_key = models.CharField("danh sách", max_length=64)
    name = models.CharField("tên bộ lọc", max_length=64)
    params = models.JSONField("tham số", default=dict)
    is_default = models.BooleanField("mở mặc định", default=False)
    is_pinned = models.BooleanField("ghim ra Bảng làm việc", default=False)
    pin_order = models.PositiveIntegerField("thứ tự ô", default=0)
    pin_display = models.CharField("cách hiện", max_length=8, choices=Display, default=Display.LIST)

    objects = SavedFilterQuerySet.as_manager()

    class Meta:
        verbose_name = "bộ lọc đã lưu"
        verbose_name_plural = "bộ lọc đã lưu"
        ordering = ["name", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "list_key", "name"], name="saved_filter_unique_name"
            ),
            models.UniqueConstraint(
                fields=["user", "list_key"],
                condition=Q(is_default=True),
                name="saved_filter_one_default",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class ChatterRecord(models.Model):
    """Dòng gắn vào một đối tượng bất kỳ. Ai xem được đối tượng thì xem được dòng của nó."""

    content_type = models.ForeignKey(ContentType, models.CASCADE, related_name="+")
    object_id = models.PositiveBigIntegerField()
    target = GenericForeignKey("content_type", "object_id")

    objects = ChatterQuerySet.as_manager()

    class Meta:
        abstract = True


class Comment(ChatterRecord):
    legacy_id = legacy_key(unique=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name="+", verbose_name="người viết"
    )
    body = models.TextField("nội dung", max_length=5000)
    created_at = models.DateTimeField("thời điểm", default=timezone.now)

    class Meta:
        verbose_name = "bình luận"
        verbose_name_plural = "bình luận"
        indexes = [models.Index(fields=["content_type", "object_id"], name="comment_target")]

    def __str__(self) -> str:
        return self.body[:50]


class Follower(ChatterRecord):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.CASCADE, related_name="+", verbose_name="người theo dõi"
    )

    class Meta:
        verbose_name = "người theo dõi"
        verbose_name_plural = "người theo dõi"
        constraints = [
            models.UniqueConstraint(
                fields=["content_type", "object_id", "user"], name="follower_unique"
            )
        ]

    def __str__(self) -> str:
        return str(self.user)


class ChangeLog(ChatterRecord):
    """Một trường đổi giá trị. Các dòng của cùng một lần lưu có chung `changed_at`."""

    legacy_id = legacy_key()
    field = models.CharField("trường", max_length=64)
    label = models.CharField("tên trường", max_length=128)
    old_value = models.TextField("giá trị cũ", blank=True)
    new_value = models.TextField("giá trị mới", blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        models.PROTECT,
        null=True,
        related_name="+",
        verbose_name="người sửa",
        help_text="Trống khi hệ thống tự sửa.",
    )
    changed_at = models.DateTimeField("thời điểm", default=timezone.now)

    class Meta:
        verbose_name = "thay đổi"
        verbose_name_plural = "thay đổi"
        indexes = [models.Index(fields=["content_type", "object_id"], name="changelog_target")]
        constraints = [
            # Một tin nhắn của site cũ có thể ghi nhiều trường đổi.
            models.UniqueConstraint(fields=["legacy_id", "label"], name="changelog_legacy_unique")
        ]

    def __str__(self) -> str:
        return f"{self.label}: {self.old_value} → {self.new_value}"


def attachment_path(attachment: Any, filename: str) -> str:
    """Tên trên đĩa sinh ngẫu nhiên; tên gốc chỉ nằm trong DB."""
    return f"attachments/{timezone.now():%Y/%m}/{uuid4().hex}{PurePath(filename).suffix.lower()}"


class Attachment(ChatterRecord):
    legacy_id = legacy_key()
    file = models.FileField("file", upload_to=attachment_path)
    name = models.CharField("tên file", max_length=255)
    size = models.PositiveIntegerField("dung lượng")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name="+", verbose_name="người gửi"
    )
    uploaded_at = models.DateTimeField("thời điểm", default=timezone.now)

    class Meta:
        verbose_name = "file đính kèm"
        verbose_name_plural = "file đính kèm"
        indexes = [models.Index(fields=["content_type", "object_id"], name="attachment_target")]
        constraints = [
            # Một tài liệu của site cũ có thể gắn vào nhiều tài sản, phiếu.
            models.UniqueConstraint(
                fields=["legacy_id", "content_type", "object_id"], name="attachment_legacy_unique"
            )
        ]

    def __str__(self) -> str:
        return self.name


class ExportLog(models.Model):
    """Ai đã xuất file gì, lúc nào, với điều kiện nào. Ghi bằng `export_log.log_export`."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name="+", verbose_name="người xuất"
    )
    title = models.CharField("nội dung", max_length=128)
    detail = models.TextField("điều kiện", blank=True)
    row_count = models.PositiveIntegerField("số dòng", default=0)
    exported_at = models.DateTimeField("thời điểm", default=timezone.now, db_index=True)

    objects = ExportLogQuerySet.as_manager()

    class Meta:
        verbose_name = "lần xuất file"
        verbose_name_plural = "nhật ký xuất file"

    def __str__(self) -> str:
        return self.title


class UsedImport(models.Model):
    """Lần xem trước CSV đã được nhập, xem `imports/receipts.py`."""

    id = models.UUIDField(primary_key=True)
    used_at = models.DateTimeField("thời điểm", default=timezone.now)

    def __str__(self) -> str:
        return str(self.pk)
