from __future__ import annotations

from datetime import date, timedelta
from typing import Any, ClassVar, Self

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from treebeard.mp_tree import MP_Node, MP_NodeManager, MP_NodeQuerySet

from apps.catalogs.models import CatalogItem
from apps.core.models import AuditedModel

from .durations import days_since
from .record_models import (
    AssetEvent,
    AssetImage,
    AssetPart,
    AssetPartner,
    LocationHistory,
)
from .scoping import SiteScopedQuerySet, sees_all_sites, site_root_paths

__all__ = [
    "Asset",
    "AssetCategory",
    "AssetClass",
    "AssetEvent",
    "AssetImage",
    "AssetPart",
    "AssetPartner",
    "AssetStatus",
    "ImportanceLevel",
    "LocationCode",
    "LocationHistory",
    "Project",
    "Site",
]
SEPARATOR = " / "


class AssetClass(models.IntegerChoices):
    """`sys_code` của site cũ."""

    LOCATION = 1, "Cơ sở vật chất/Vị trí"
    EQUIPMENT = 2, "Thiết bị"
    TOOL = 3, "Công cụ dụng cụ"


class AssetCategory(MP_Node, AuditedModel):
    """Danh mục tài sản. Ba gốc cố định ứng với ba lớp; mục con mang lớp của gốc."""

    name = models.CharField("tên", max_length=128)
    sys_code = models.PositiveSmallIntegerField("lớp tài sản", choices=AssetClass, editable=False)

    class Meta:
        verbose_name = "danh mục tài sản"
        verbose_name_plural = "danh mục tài sản"

    def __str__(self) -> str:
        return self.name

    @property
    def indented_name(self) -> str:
        return f"{'— ' * (self.depth - 1)}{self.name}"


class AssetStatus(CatalogItem):
    blocks_generation = models.BooleanField(
        "chặn tự sinh phiếu",
        default=False,
        help_text="Tài sản ở trạng thái này không được sinh phiếu từ kế hoạch bảo trì.",
    )

    class Meta(CatalogItem.Meta):
        verbose_name = "trạng thái tài sản"
        verbose_name_plural = "trạng thái tài sản"


class ImportanceLevel(CatalogItem):
    class Meta(CatalogItem.Meta):
        verbose_name = "mức quan trọng"
        verbose_name_plural = "mức quan trọng"


class LocationCode(CatalogItem):
    class Meta(CatalogItem.Meta):
        verbose_name = "mã vị trí tài sản"
        verbose_name_plural = "mã vị trí tài sản"
        ordering = ["code", "pk"]

    def __str__(self) -> str:
        return f"{self.code} · {self.name}" if self.code else self.name


class AssetQuerySet(SiteScopedQuerySet["Asset"], MP_NodeQuerySet):
    asset_path = ""


class AssetManager(MP_NodeManager.from_queryset(AssetQuerySet)):  # type: ignore[misc]
    def get_queryset(self) -> AssetQuerySet:
        # MP_NodeManager gọi thẳng MP_NodeQuerySet, nên phải ghi đè.
        return AssetQuerySet(self.model, using=self._db).order_by("path")


class Asset(MP_Node, AuditedModel):
    """Tài sản. Tạo, đổi tên qua `services.py`; ghi thẳng sẽ làm lệch cây và `full_name`."""

    class Placement(models.TextChoices):
        PART_OF = "part_of", "Thành phần của"
        LOCATED_AT = "located_at", "Tại vị trí"

    name = models.CharField("tên", max_length=255)
    full_name = models.TextField("tên đầy đủ", editable=False)
    code = models.CharField(
        "mã", max_length=128, blank=True, help_text="Có thể trùng: dữ liệu cũ có mã trùng."
    )
    extra_code = models.CharField("mã phụ", max_length=128, blank=True)
    category = models.ForeignKey(
        AssetCategory, models.PROTECT, related_name="assets", verbose_name="loại"
    )
    asset_class = models.PositiveSmallIntegerField(
        "lớp tài sản", choices=AssetClass, editable=False, db_index=True
    )
    placement = models.CharField(
        "loại vị trí", max_length=16, choices=Placement, default=Placement.PART_OF
    )
    status = models.ForeignKey(
        AssetStatus,
        models.PROTECT,
        null=True,
        blank=True,
        related_name="assets",
        verbose_name="trạng thái tài sản",
    )
    importance = models.ForeignKey(
        ImportanceLevel,
        models.PROTECT,
        null=True,
        blank=True,
        related_name="assets",
        verbose_name="mức quan trọng",
    )
    serial = models.CharField("serial", max_length=128, blank=True)
    model_name = models.CharField("model", max_length=128, blank=True)
    origin = models.CharField("xuất xứ", max_length=128, blank=True)
    barcode = models.CharField("mã vạch", max_length=128, blank=True)
    managing_department = models.ForeignKey(
        "accounts.Department",
        models.PROTECT,
        null=True,
        blank=True,
        related_name="managed_assets",
        verbose_name="bộ phận quản lý/sử dụng",
    )
    location_code = models.ForeignKey(
        LocationCode,
        models.PROTECT,
        null=True,
        blank=True,
        related_name="assets",
        verbose_name="vị trí chi tiết",
    )
    aisle = models.IntegerField("gian", null=True, blank=True)
    row = models.IntegerField("dòng", null=True, blank=True)
    bin = models.IntegerField("kệ", null=True, blank=True)
    manufacturer = models.ForeignKey(
        "catalogs.Partner",
        models.PROTECT,
        null=True,
        blank=True,
        related_name="manufactured_assets",
        verbose_name="nhà sản xuất",
    )
    supplier = models.ForeignKey(
        "catalogs.Partner",
        models.PROTECT,
        null=True,
        blank=True,
        related_name="supplied_assets",
        verbose_name="nhà cung cấp",
    )
    partner = models.ForeignKey(
        "catalogs.Partner",
        models.PROTECT,
        null=True,
        blank=True,
        related_name="supported_assets",
        verbose_name="đối tác (hỗ trợ,...)",
    )
    purchase_date = models.DateField("ngày mua", null=True, blank=True)
    manufactured_date = models.DateField("ngày sản xuất", null=True, blank=True)
    in_service_date = models.DateField("ngày bắt đầu sử dụng", null=True, blank=True)
    service_life_days = models.PositiveIntegerField(
        "thời gian sử dụng (ngày)",
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(36500)],
        help_text="Dùng được bao nhiêu ngày thì phải bảo trì. Ngày bảo trì tự tính từ số này.",
    )
    depreciation_years = models.DecimalField(
        "số năm khấu hao", max_digits=5, decimal_places=2, null=True, blank=True
    )
    warranty_start = models.DateField("ngày bắt đầu bảo hành", null=True, blank=True)
    warranty_end = models.DateField("ngày hết hạn bảo hành", null=True, blank=True)
    calibration_cycle = models.CharField("chu kỳ hiệu chuẩn", max_length=128, blank=True)
    description = models.TextField("mô tả", blank=True)
    note = models.TextField("ghi chú", blank=True)
    employees = models.ManyToManyField(
        "accounts.Employee", blank=True, related_name="used_assets", verbose_name="người dùng"
    )
    boms = models.ManyToManyField(
        "catalogs.Bom", blank=True, related_name="assets", verbose_name="BOM"
    )

    objects: ClassVar[AssetManager] = AssetManager()

    class Meta:
        verbose_name = "tài sản"
        verbose_name_plural = "tài sản"

    def __str__(self) -> str:
        return self.full_name

    @property
    def parent_name(self) -> str:
        return self.full_name[: -len(SEPARATOR + self.name)]

    @property
    def maintenance_date(self) -> date | None:
        """Ngày bắt đầu sử dụng cộng thời gian sử dụng (FR-013)."""
        if self.in_service_date is None or self.service_life_days is None:
            return None
        return self.in_service_date + timedelta(days=self.service_life_days)

    @property
    def usage_duration(self) -> int | None:
        """Số ngày đã sử dụng (FR-013)."""
        return days_since(self.in_service_date, timezone.localdate())

    @property
    def life_duration(self) -> int | None:
        """Tuổi thọ tính từ ngày sản xuất, số ngày (FR-013)."""
        return days_since(self.manufactured_date, timezone.localdate())


class SiteQuerySet(models.QuerySet["Site"]):
    def visible_to(self, user: Any) -> Self:
        """Site cũng là dữ liệu có phạm vi: tên gốc của Site khác không được lộ."""
        if sees_all_sites(user):
            return self.all()
        if not user.is_active:
            return self.none()
        # Truy vấn con, không join thẳng: join làm Count("users") chỉ đếm được chính người xem.
        members = Site.users.through.objects.filter(user=user.pk)
        return self.filter(pk__in=members.values("site"))

    def delete(self) -> tuple[int, dict[str, int]]:
        raise ValidationError(Site.NOT_DELETABLE)


class Site(AuditedModel):
    """Một nhánh cây tài sản và những người được xem nhánh đó."""

    NOT_DELETABLE = "Không xoá được Site."

    name = models.CharField("tên Site", max_length=128, unique=True)
    root = models.ForeignKey(
        Asset,
        models.PROTECT,
        null=True,
        blank=True,
        related_name="sites",
        verbose_name="tài sản gốc",
        help_text="Người của Site thấy tài sản này và mọi tài sản bên dưới.",
    )
    users = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="sites", verbose_name="người dùng"
    )
    is_system = models.BooleanField("của hệ thống", default=False, editable=False)

    objects = SiteQuerySet.as_manager()

    class Meta:
        verbose_name = "Site"
        verbose_name_plural = "Site"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self.pk:
            stored = Site.objects.filter(pk=self.pk, is_system=True).values("name", "root_id")
            if any(row != {"name": self.name, "root_id": self.root_id} for row in stored):
                raise ValidationError("Không sửa được tên và tài sản gốc của Site hệ thống.")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ValidationError(self.NOT_DELETABLE)


class ProjectQuerySet(SiteScopedQuerySet["Project"]):
    asset_path = "site__root"

    def visible_to(self, user: Any) -> Any:
        """Thêm các dự án dùng chung, cho người được gán ít nhất một Site có tài sản."""
        visible = super().visible_to(user)
        if sees_all_sites(user) or not site_root_paths(user):
            return visible
        return visible | self.filter(site__is_system=True)


class Project(AuditedModel):
    name = models.CharField("tên", max_length=255)
    site = models.ForeignKey(Site, models.PROTECT, related_name="projects", verbose_name="Site")
    description = models.TextField("mô tả", blank=True)
    start_date = models.DateField("ngày bắt đầu", null=True, blank=True)
    end_date = models.DateField("ngày kết thúc dự kiến", null=True, blank=True)

    objects = ProjectQuerySet.as_manager()

    class Meta:
        verbose_name = "dự án"
        verbose_name_plural = "dự án"
        ordering = ["name", "pk"]

    @property
    def is_shared(self) -> bool:
        """Thuộc Site hệ thống: loại công việc chung của cả nhà máy (người dùng chốt 2026-12-25)."""
        return self.site.is_system

    def __str__(self) -> str:
        return self.name
