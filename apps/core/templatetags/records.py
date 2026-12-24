from __future__ import annotations

from decimal import Decimal
from typing import Any

from django import template
from django.template.loader import render_to_string
from django.utils.safestring import SafeString

from apps.core.chatter.services import as_text, label_of

from .lists import money

register = template.Library()


@register.simple_tag(takes_context=True)
def record_field(context: Any, name: str) -> SafeString:
    """Ô nhập nếu `form` có ô này, không thì giá trị của `record` ở dạng chữ."""
    form = context["form"]
    if form is not None and name in form.fields:
        return render_to_string("partials/form_field.html", {"field": form[name]})
    record = context["record"]
    return locked_field(label_of(record, name), shown_value(record, name))


def locked_field(label: Any, value: str) -> SafeString:
    return render_to_string("partials/locked_field.html", {"label": label, "value": value})


def shown_value(record: Any, name: str) -> str:
    value = getattr(record, name)
    return money(value) if isinstance(value, Decimal) else as_text(record, name)
