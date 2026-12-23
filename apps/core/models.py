from __future__ import annotations

from django.conf import settings
from django.db import models


class AuditedModel(models.Model):
    """Phần chung của mọi bảng nghiệp vụ: mã ở site cũ, ai tạo, ai sửa."""

    legacy_id = models.PositiveBigIntegerField(
        "id ở site cũ", unique=True, null=True, blank=True, editable=False
    )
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
