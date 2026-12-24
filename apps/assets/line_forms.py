from __future__ import annotations

from apps.core.forms import ActiveChoicesForm, day_input, moment_input
from apps.core.lists.lookups import LookupSelect
from apps.planning.triggers import evaluate_event_rules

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

    def save(self, commit: bool = True) -> AssetEvent:
        """Sự kiện mới thì xét luật sinh phiếu. Sửa sự kiện cũ thì không."""
        adding = self.instance.pk is None
        event: AssetEvent = super().save(commit)
        if adding:
            evaluate_event_rules(event)
        return event
