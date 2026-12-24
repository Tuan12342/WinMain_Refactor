from __future__ import annotations

from apps.core.forms import ActiveChoicesForm
from apps.core.lists.lookups import LookupSelect

from .models import BomLine


class BomLineForm(ActiveChoicesForm):
    class Meta:
        model = BomLine
        fields = ("part", "quantity", "price", "uom")
        widgets = {"part": LookupSelect("parts")}
