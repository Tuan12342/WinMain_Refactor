from __future__ import annotations

from apps.core.crud.definition import CatalogDefinition, register

from .models import Department, Employee, Job
from .people_forms import DepartmentForm, EmployeeForm

PEOPLE = "Tổ chức"

register(
    CatalogDefinition(
        "employees",
        Employee,
        PEOPLE,
        ("code", "name", "department", "job", "work_phone", "active"),
        (
            "code",
            "name",
            "user",
            "department",
            "job",
            "manager",
            "work_email",
            "work_phone",
            "mobile",
            "active",
        ),
        EmployeeForm,
        select_related=("department", "job"),
    ),
    CatalogDefinition(
        "departments",
        Department,
        PEOPLE,
        ("name", "parent", "manager"),
        ("name", "parent", "manager"),
        DepartmentForm,
        search=("name",),
        select_related=("parent", "manager"),
    ),
    CatalogDefinition("jobs", Job, PEOPLE, ("name",), ("name",), search=("name",)),
)
