"""Các bảng đi kèm một tài sản. Import từ `models.py`; ở đây chỉ nhắc `Asset` bằng tên."""

from __future__ import annotations

from typing import Any, Self
from uuid import uuid4

from django.db import models
from django.db.models import Case, F, Q, Value, When
from django.utils import timezone

from apps.core.model_fields import money_field, quantity_field
from apps.core.models import AuditedModel

from .scoping import SiteScopedQuerySet, sees_all_sites, site_root_paths

HIDDEN_PLACE = "(ngoài Site của bạn)"
REMOVED_PLACE = "(vị trí đã xoá)"


def image_path(image: Any, filename: str) -> str:
    """Tên trên đĩa sinh ngẫu nhiên; `images.py` đặt đuôi theo nội dung thật của ảnh."""
    return f"assets/{timezone.now():%Y/%m}/{uuid4().hex}.{filename.rpartition('.')[2]}"


class AssetImageQuerySet(SiteScopedQuerySet["AssetImage"]):
    pass


class AssetImage(AuditedModel):
    """Một trong bốn ảnh. Ghi qua `images.py`: ở đó ảnh được kiểm, bỏ metadata, tạo ảnh nhỏ."""

    SLOTS = (1, 2, 3, 4)

    asset = models.ForeignKey(
        "assets.Asset", models.CASCADE, related_name="images", verbose_name="tài sản"
    )
    slot = models.PositiveSmallIntegerField("ô ảnh")
    file = models.FileField("ảnh", upload_to=image_path)
    thumbnail = models.FileField("ảnh nhỏ", upload_to=image_path)

    objects = AssetImageQuerySet.as_manager()

    class Meta:
        verbose_name = "ảnh tài sản"
        verbose_name_plural = "ảnh tài sản"
        ordering = ["slot"]
        constraints = [
            models.UniqueConstraint(fields=["asset", "slot"], name="asset_image_one_per_slot"),
            models.CheckConstraint(
                condition=Q(slot__gte=1, slot__lte=4), name="asset_image_slot_1_to_4"
            ),
        ]

    def __str__(self) -> str:
        return f"Ảnh {self.slot}"


class AssetPartQuerySet(SiteScopedQuerySet["AssetPart"]):
    pass


class AssetPart(AuditedModel):
    asset = models.ForeignKey(
        "assets.Asset", models.CASCADE, related_name="parts", verbose_name="tài sản"
    )
    part = models.ForeignKey(
        "catalogs.Part", models.PROTECT, related_name="+", verbose_name="vật tư"
    )
    quantity = quantity_field("SL")
    price = money_field("giá")
    uom = models.ForeignKey(
        "catalogs.Uom", models.PROTECT, null=True, blank=True, related_name="+", verbose_name="ĐVT"
    )
    installed_on = models.DateField("ngày lắp đặt", null=True, blank=True)

    objects = AssetPartQuerySet.as_manager()

    class Meta:
        verbose_name = "phụ tùng trên thiết bị"
        verbose_name_plural = "phụ tùng trên thiết bị"
        ordering = ["pk"]

    def __str__(self) -> str:
        return str(self.part)


class AssetPartnerQuerySet(SiteScopedQuerySet["AssetPartner"]):
    pass


class AssetPartner(AuditedModel):
    class Role(models.TextChoices):
        MANUFACTURER = "manufacturer", "Nhà sản xuất"
        SUPPLIER = "supplier", "Nhà cung cấp"
        SERVICE = "service", "Nhà cung cấp dịch vụ"

    asset = models.ForeignKey(
        "assets.Asset", models.CASCADE, related_name="partners", verbose_name="tài sản"
    )
    partner = models.ForeignKey(
        "catalogs.Partner", models.PROTECT, related_name="+", verbose_name="đối tác"
    )
    role = models.CharField("loại vai trò", max_length=16, choices=Role)
    part_number = models.CharField("Part Number", max_length=64, blank=True)

    objects = AssetPartnerQuerySet.as_manager()

    class Meta:
        verbose_name = "đối tác của tài sản"
        verbose_name_plural = "đối tác của tài sản"
        ordering = ["pk"]

    def __str__(self) -> str:
        return str(self.partner)

    @property
    def role_label(self) -> str:
        return str(self.Role(self.role).label)


class AssetEventQuerySet(SiteScopedQuerySet["AssetEvent"]):
    pass


class AssetEvent(AuditedModel):
    """Sự kiện xảy ra với tài sản. Phase 8 sinh phiếu từ bảng này."""

    asset = models.ForeignKey(
        "assets.Asset", models.CASCADE, related_name="events", verbose_name="tài sản"
    )
    event_type = models.ForeignKey(
        "catalogs.EventType", models.PROTECT, related_name="+", verbose_name="loại sự kiện"
    )
    occurred_at = models.DateTimeField("ngày phát sinh")
    description = models.TextField("mô tả", blank=True)

    objects = AssetEventQuerySet.as_manager()

    class Meta:
        verbose_name = "sự kiện của tài sản"
        verbose_name_plural = "sự kiện của tài sản"
        ordering = ["-occurred_at", "-pk"]

    def __str__(self) -> str:
        return str(self.event_type)


class LocationHistoryQuerySet(SiteScopedQuerySet["LocationHistory"]):
    def visible_to(self, user: Any) -> Self:
        """Thêm `source_text`, `target_text`: tên vị trí người xem được đọc, trống là không được.

        Tên lưu lúc chuyển là đường dẫn của khi đó, có thể thuộc Site khác dù vị trí ấy nay đã sang
        Site của người xem. Nên chỉ người thấy mọi Site đọc tên cũ; người khác đọc tên hiện tại.
        """
        visible = super().visible_to(user)
        if sees_all_sites(user):
            return visible.annotate(source_text=F("from_name"), target_text=F("to_name"))
        paths = site_root_paths(user)
        return visible.annotate(
            source_text=name_within("from_asset", paths), target_text=name_within("to_asset", paths)
        )


def name_within(field: str, paths: list[str]) -> Any:
    condition = Q(pk__in=[])
    for path in paths:
        condition |= Q(**{f"{field}__path__startswith": path})
    return Case(
        When(condition, then=F(f"{field}__full_name")),
        default=Value(""),
        output_field=models.TextField(),
    )


class LocationHistory(AuditedModel):
    """Một lần đổi vị trí. Ghi qua `relocation.relocate`.

    Giữ cả khoá ngoại lẫn tên lúc chuyển: đủ để biết cần chuyển ngược về đâu, và vẫn đọc được khi
    vị trí cũ đã bị xoá.
    """

    asset = models.ForeignKey(
        "assets.Asset", models.CASCADE, related_name="moves", verbose_name="tài sản"
    )
    from_asset = models.ForeignKey(
        "assets.Asset", models.SET_NULL, null=True, related_name="+", verbose_name="vị trí nguồn"
    )
    to_asset = models.ForeignKey(
        "assets.Asset", models.SET_NULL, null=True, related_name="+", verbose_name="vị trí đích"
    )
    from_name = models.TextField("tên vị trí nguồn", blank=True)
    to_name = models.TextField("tên vị trí đích")
    from_code = models.ForeignKey(
        "assets.LocationCode",
        models.PROTECT,
        null=True,
        related_name="+",
        verbose_name="mã vị trí cũ",
    )
    to_code = models.ForeignKey(
        "assets.LocationCode",
        models.PROTECT,
        null=True,
        related_name="+",
        verbose_name="mã vị trí mới",
    )
    responsible = models.ForeignKey(
        "accounts.Employee",
        models.PROTECT,
        null=True,
        related_name="+",
        verbose_name="chịu trách nhiệm",
    )
    moved_at = models.DateTimeField("ngày thay đổi vị trí", db_index=True)
    reason = models.TextField("lý do thay đổi vị trí", blank=True)
    asset_count = models.PositiveIntegerField("số tài sản chuyển cùng", default=1)

    objects = LocationHistoryQuerySet.as_manager()

    class Meta:
        verbose_name = "lịch sử thay đổi vị trí"
        verbose_name_plural = "lịch sử thay đổi vị trí"
        ordering = ["-moved_at", "-pk"]

    def __str__(self) -> str:
        return f"{self.asset}, {timezone.localtime(self.moved_at):%d-%m-%Y}"

    # Không lấy qua `visible_to` thì không biết người xem là ai, nên coi như không được xem.

    @property
    def source_label(self) -> str:
        if not self.from_name:
            return ""
        return getattr(self, "source_text", "") or missing_label(self.from_asset_id)

    @property
    def target_label(self) -> str:
        return getattr(self, "target_text", "") or missing_label(self.to_asset_id)


def missing_label(place: int | None) -> str:
    return REMOVED_PLACE if place is None else HIDDEN_PLACE
