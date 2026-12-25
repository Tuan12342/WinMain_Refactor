"""Tồn kho chỉ để xem, chép từ báo cáo của Oracle ERP. Nhập, xuất kho vẫn làm trên ERP."""

from __future__ import annotations

from typing import Any, Self

from django.conf import settings
from django.db import models

from apps.catalogs.models import Part, Uom


class StockReport(models.Model):
    """Một lần nạp báo cáo."""

    organization = models.CharField("đơn vị kho", max_length=16)
    reported_at = models.DateTimeField("thời điểm của báo cáo")
    imported_at = models.DateTimeField("lúc nạp", auto_now_add=True)
    imported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        models.SET_NULL,
        null=True,
        related_name="+",
        verbose_name="người nạp",
    )
    item_count = models.PositiveIntegerField("số dòng tồn")
    new_part_count = models.PositiveIntegerField("vật tư thêm mới")
    emptied_count = models.PositiveIntegerField("dòng hết tồn")

    class Meta:
        verbose_name = "lần nạp tồn kho"
        verbose_name_plural = "lần nạp tồn kho"
        ordering = ["-pk"]

    def __str__(self) -> str:
        return f"{self.organization} {self.reported_at:%d-%m-%Y %H:%M}"


class Warehouse(models.Model):
    code = models.CharField("mã kho", max_length=32, unique=True)
    name = models.CharField("tên kho", max_length=255)
    organization = models.CharField("đơn vị kho", max_length=16, db_index=True)

    class Meta:
        verbose_name = "kho"
        verbose_name_plural = "kho"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class StockItemQuerySet(models.QuerySet["StockItem"]):
    def visible_to(self, user: Any) -> Self:
        """Kho dùng chung cả công ty, không thuộc Site nào; chỉ cần quyền xem."""
        return self.all()


class StockItem(models.Model):
    """Tồn của một mã ERP trong một kho. Hết hàng thì còn dòng với số 0, để nhớ mã ERP nào ứng
    với vật tư nào."""

    warehouse = models.ForeignKey(
        Warehouse, models.PROTECT, related_name="items", verbose_name="kho"
    )
    part = models.ForeignKey(
        Part, models.PROTECT, related_name="stock_items", verbose_name="vật tư"
    )
    erp_code = models.CharField("mã ERP", max_length=32, db_index=True)
    quantity = models.DecimalField("tồn", max_digits=17, decimal_places=3)
    """Không chặn số âm: ERP cho phép, và số ở đây phải giống ERP."""
    uom = models.ForeignKey(Uom, models.PROTECT, related_name="+", verbose_name="ĐVT")
    report = models.ForeignKey(
        StockReport, models.PROTECT, related_name="items", verbose_name="báo cáo"
    )

    objects = StockItemQuerySet.as_manager()

    class Meta:
        verbose_name = "tồn kho"
        verbose_name_plural = "tồn kho"
        constraints = [
            models.UniqueConstraint(fields=["warehouse", "erp_code"], name="stock_item_unique"),
        ]

    def __str__(self) -> str:
        return f"{self.erp_code} · {self.part}"
