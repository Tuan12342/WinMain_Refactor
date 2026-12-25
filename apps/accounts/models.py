from __future__ import annotations

from typing import Any, ClassVar

from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models
from django.db.models import F, Q

from apps.core.models import AuditedModel, legacy_key

from .roles import EXTRA_PERMISSIONS


class UserManager(DjangoUserManager["User"]):
    def create_superuser(
        self,
        username: str,
        email: str | None = None,
        password: str | None = None,
        **extra_fields: Any,
    ) -> User:
        # Người chạy lệnh tự đặt mật khẩu của mình, không cần buộc đổi.
        extra_fields.setdefault("must_change_password", False)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    legacy_id = legacy_key(unique=True)
    must_change_password = models.BooleanField(
        "phải đổi mật khẩu",
        default=True,
        help_text="Bật khi mật khẩu do người khác đặt. Tự tắt sau khi người dùng đổi mật khẩu.",
    )

    offered_tiles = models.JSONField(
        "các ô mặc định đã từng thêm vào Bảng làm việc", default=list, blank=True, editable=False
    )

    objects: ClassVar[UserManager] = UserManager()

    class Meta(AbstractUser.Meta):
        verbose_name = "người dùng"
        verbose_name_plural = "người dùng"
        permissions = (
            ("view_all_sites", "Xem dữ liệu của mọi Site"),
            *((extra.codename, extra.label) for extra in EXTRA_PERMISSIONS),
        )

    def get_full_name(self) -> str:
        """Tên tiếng Việt: họ trước, tên sau."""
        return f"{self.last_name} {self.first_name}".strip()

    @property
    def display_name(self) -> str:
        """Tên để in ra giấy: không kèm tên đăng nhập, trừ khi chưa khai họ tên."""
        return self.get_full_name() or self.username

    def __str__(self) -> str:
        full_name = self.get_full_name()
        return f"{full_name} ({self.username})" if full_name else self.username


class LoginAttempt(models.Model):
    """Một lần đăng nhập sai. Đăng nhập đúng thì xoá các dòng cùng tên và IP."""

    username = models.CharField("tên đăng nhập", max_length=150)
    ip_address = models.GenericIPAddressField("địa chỉ IP")
    attempted_at = models.DateTimeField("thời điểm", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "lần đăng nhập sai"
        verbose_name_plural = "lần đăng nhập sai"
        indexes = [
            models.Index(fields=["username", "ip_address"], name="login_attempt_user_ip"),
        ]

    def __str__(self) -> str:
        return f"{self.username} @ {self.ip_address}"


class Department(AuditedModel):
    name = models.CharField("tên phòng/ban", max_length=128)
    parent = models.ForeignKey(
        "self",
        models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="phòng/ban cấp trên",
    )
    manager = models.ForeignKey(
        "Employee",
        models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_departments",
        verbose_name="quản lý",
    )

    class Meta:
        verbose_name = "phòng/ban"
        verbose_name_plural = "phòng/ban"
        ordering = ["name", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(parent__isnull=True) | ~Q(parent=F("pk")),
                name="department_not_own_parent",
            )
        ]

    def __str__(self) -> str:
        return self.name


class Job(AuditedModel):
    name = models.CharField("tên chức vụ", max_length=128)

    class Meta:
        verbose_name = "chức vụ"
        verbose_name_plural = "chức vụ"
        ordering = ["name", "pk"]

    def __str__(self) -> str:
        return self.name


class Employee(AuditedModel):
    """Người làm việc. Không lưu CMND, ngày sinh, tài khoản ngân hàng, địa chỉ nhà."""

    code = models.CharField("mã", max_length=64, blank=True)
    name = models.CharField("tên", max_length=128)
    user = models.OneToOneField(
        User,
        models.SET_NULL,
        null=True,
        blank=True,
        related_name="employee",
        verbose_name="tài khoản đăng nhập",
    )
    department = models.ForeignKey(
        Department,
        models.PROTECT,
        null=True,
        blank=True,
        related_name="employees",
        verbose_name="phòng/ban",
    )
    job = models.ForeignKey(
        Job,
        models.PROTECT,
        null=True,
        blank=True,
        related_name="employees",
        verbose_name="chức vụ",
    )
    manager = models.ForeignKey(
        "self",
        models.SET_NULL,
        null=True,
        blank=True,
        related_name="subordinates",
        verbose_name="quản lý",
    )
    work_email = models.EmailField("email công việc", blank=True)
    work_phone = models.CharField("điện thoại công ty", max_length=32, blank=True)
    mobile = models.CharField("di động", max_length=32, blank=True)
    active = models.BooleanField("đang làm việc", default=True)

    class Meta:
        verbose_name = "nhân viên"
        verbose_name_plural = "nhân viên"
        ordering = ["name", "pk"]

    def __str__(self) -> str:
        return self.name
