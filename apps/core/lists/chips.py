from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from django.db.models import Model
from django.forms import ChoiceField, ModelChoiceField

if TYPE_CHECKING:
    from .state import ListState


@dataclass(frozen=True)
class Chip:
    label: str
    remove_url: str


def chips_of(state: ListState, without_preset: str = "") -> list[Chip]:
    """Mỗi điều kiện đang áp dụng, kèm link bỏ riêng điều kiện đó.

    `without_preset` là bộ lọc sẵn đã hiện thành tab nên không cần chip.
    """
    chips = []
    if state.query:
        chips.append(Chip(f"Tìm “{state.query}”", state.url(q="")))
    for key in state.presets:
        if key == without_preset:
            continue
        rest = [other for other in state.presets if other != key]
        chips.append(Chip(state.definition.presets[key].label, state.url(preset=rest)))
    form = state.filterset.form
    for name in state.filters:
        field = form.fields[name]
        value = describe(form.cleaned_data[name])
        if isinstance(field, ChoiceField) and not isinstance(field, ModelChoiceField):
            choices: Any = field.choices
            value = str(dict(choices).get(value, value))
        chips.append(Chip(f"{field.label}: {value}", state.url(**{name: ""})))
    if state.date_from or state.date_to:
        days = [
            f"{word} {day:%d-%m-%Y}"
            for word, day in (("từ", state.date_from), ("đến", state.date_to))
            if day
        ]
        label = f"{state.definition.date_fields[state.date_field]} {' '.join(days)}"
        chips.append(Chip(label, state.url(date_field="", date_from="", date_to="")))
    return chips


def describe(value: Any) -> str:
    if isinstance(value, str | Model):
        return str(value)
    return ", ".join(str(item) for item in value)
