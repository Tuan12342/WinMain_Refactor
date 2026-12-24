from __future__ import annotations

from typing import Any

from django.db import models

from apps.assets.scoping import SiteScopedQuerySet
from apps.core.models import AuditedModel


def measured(label: str, *, digits: int = 18, **options: Any) -> Any:
    return models.DecimalField(label, max_digits=digits, decimal_places=3, **options)


class MeterQuerySet(SiteScopedQuerySet["Meter"]):
    pass


class Meter(AuditedModel):
    """Thông số của một tài sản, ví dụ giờ chạy hay độ rung.

    Giá trị cuối và trước chỉ được ghi bởi `services`; chúng chép từ hai lần đọc nhập sau cùng.
    """

    asset = models.ForeignKey(
        "assets.Asset", models.PROTECT, related_name="meters", verbose_name="tài sản"
    )
    name = models.CharField("tên thông số", max_length=255)
    uom = models.ForeignKey(
        "catalogs.Uom", models.PROTECT, related_name="+", verbose_name="đơn vị tính"
    )
    enabled = models.BooleanField(
        "cho phép nhập", default=True, help_text="Tắt thì không nhận lần đọc mới."
    )
    last_value = measured("giá trị cuối", null=True, editable=False)
    last_read_at = models.DateTimeField("ngày đọc cuối", null=True, editable=False, db_index=True)
    previous_value = measured("giá trị trước", null=True, editable=False)
    previous_read_at = models.DateTimeField("ngày đọc trước", null=True, editable=False)
    difference = measured("chênh lệch", null=True, editable=False)

    objects = MeterQuerySet.as_manager()

    class Meta:
        verbose_name = "thông số"
        verbose_name_plural = "thông số"

    def __str__(self) -> str:
        # Tên lặp lại ở nhiều tài sản nên luôn kèm tài sản. Liệt kê nhiều dòng thì nạp sẵn `asset`.
        return f"{self.name} · {self.asset.name}"

    def redact_log(self, changes: Any, user: Any) -> None:
        """Khối trao đổi gọi trước khi hiện nhật ký: tài sản cũ có thể thuộc Site khác."""
        from apps.workorders.redaction import redact_log

        redact_log(self, changes, user)

    @property
    def enabled_label(self) -> str:
        return "Đang dùng" if self.enabled else "Đã tắt"


class MeterReadingQuerySet(SiteScopedQuerySet["MeterReading"]):
    asset_path = "meter__asset"


class MeterReading(AuditedModel):
    """Một lần đọc. Thứ tự là thứ tự nhập (`pk`), không phải ngày đọc. Người nhập: `created_by`."""

    meter = models.ForeignKey(
        Meter, models.PROTECT, related_name="readings", verbose_name="thông số"
    )
    read_at = models.DateTimeField("ngày đọc", db_index=True)
    # Ít hơn một chữ số, để chênh lệch của hai giá trị bất kỳ luôn vừa cột.
    value = measured("giá trị", digits=17)
    difference = measured("chênh lệch", editable=False)
    notes = models.CharField("ghi chú", max_length=255, blank=True)

    objects = MeterReadingQuerySet.as_manager()

    class Meta:
        verbose_name = "lần đọc thông số"
        verbose_name_plural = "lần đọc thông số"
        indexes = [models.Index(fields=["meter", "read_at"], name="meterreading_by_time")]

    def __str__(self) -> str:
        from .labels import reading_text

        return reading_text(self)
