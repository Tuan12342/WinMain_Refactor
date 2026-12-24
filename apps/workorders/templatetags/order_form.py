from __future__ import annotations

from decimal import Decimal
from typing import Any

from django import template
from django.template.loader import render_to_string
from django.utils.safestring import SafeString

from apps.core.chatter.services import as_text
from apps.core.templatetags.lists import money
from apps.workorders.forms import WorkOrderForm

register = template.Library()


@register.simple_tag(takes_context=True)
def order_field(context: Any, name: str) -> SafeString:
    """Ô nhập nếu người xem sửa được, không thì chữ thường."""
    form = context["form"]
    if form is not None and name in form.fields:
        return render_to_string("partials/form_field.html", {"field": form[name]})
    if name == "related_assets":
        # Tài sản đã chuyển sang Site khác không được hiện tên.
        value = ", ".join(str(asset) for asset in context["related_assets"])
    else:
        value = shown_value(context["order"], name)
    label = WorkOrderForm.base_fields[name].label
    return render_to_string("workorders/locked_field.html", {"label": label, "value": value})


def shown_value(order: Any, name: str) -> str:
    value = getattr(order, name)
    if isinstance(value, Decimal):
        return money(value)
    return as_text(order, name)
