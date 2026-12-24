from __future__ import annotations

from apps.core.lists.lookups import Lookup, register_lookup

from .models import Partner

register_lookup(
    Lookup(
        "partners", "catalogs.view_partner", lambda user: Partner.objects.all(), ("code", "name")
    ),
)
