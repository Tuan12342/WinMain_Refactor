from __future__ import annotations

from apps.core.lists.lookups import Lookup, register_lookup

from .models import Part, Partner, Task

register_lookup(
    Lookup(
        "partners", "catalogs.view_partner", lambda user: Partner.objects.all(), ("code", "name")
    ),
    Lookup(
        "active-partners",
        "catalogs.view_partner",
        lambda user: Partner.objects.filter(active=True),
        ("code", "name"),
    ),
    Lookup(
        "parts",
        "catalogs.view_part",
        lambda user: Part.objects.filter(active=True),
        ("code", "name"),
    ),
    Lookup("tasks", "catalogs.view_task", lambda user: Task.objects.filter(active=True), ("name",)),
)
