from __future__ import annotations

from apps.core.forms import ActiveChoicesForm, day_input, moment_input
from apps.core.lists.lookups import LookupSelect

from .record_models import AssetEvent, AssetPart, AssetPartner


class AssetPartForm(ActiveChoicesForm):
    class Meta:
        model = AssetPart
        fields = ("part", "quantity", "price", "uom", "installed_on")
        widgets = {"part": LookupSelect("parts"), "installed_on": day_input()}


class AssetPartnerForm(ActiveChoicesForm):
    class Meta:
        model = AssetPartner
        fields = ("partner", "role", "part_number")
        widgets = {"partner": LookupSelect("active-partners")}


class AssetEventForm(ActiveChoicesForm):
    class Meta:
        model = AssetEvent
        fields = ("event_type", "occurred_at", "description")
        widgets = {"occurred_at": moment_input()}
