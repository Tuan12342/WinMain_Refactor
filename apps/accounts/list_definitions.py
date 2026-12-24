from __future__ import annotations

from apps.core.lists.lookups import Lookup, register_lookup

from .models import Department, Employee

register_lookup(
    Lookup(
        "employees",
        "accounts.view_employee",
        lambda user: Employee.objects.all(),
        ("code", "name"),
    ),
    # Ô nhập chỉ chọn người đang làm; ô lọc danh sách vẫn tìm được người đã nghỉ.
    Lookup(
        "active-employees",
        "accounts.view_employee",
        lambda user: Employee.objects.filter(active=True),
        ("code", "name"),
    ),
    Lookup(
        "departments", "accounts.view_department", lambda user: Department.objects.all(), ("name",)
    ),
)
