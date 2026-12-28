from __future__ import annotations

import json
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from django import template
from django.template.loader import render_to_string
from django.utils.safestring import SafeString

from apps.core.formats import format_number, trimmed
from apps.core.lists.definition import ListDefinition

register = template.Library()


@register.simple_tag(takes_context=True)
def list_row(context: Any, definition: ListDefinition, item: Any) -> SafeString:
    columns = definition.table_columns_for(context["request"].user)
    cells = [(c, c.value(item), c.second(item) if c.second else None) for c in columns]
    tone = definition.tone(item)
    # Ô khác đã ghi chữ quá hạn, hoặc đúng chữ của badge, thì badge cạnh trạng thái chỉ lặp lại.
    said = [note for _, _, note in cells if note]
    is_said = any(note.is_late or (tone and note.text == tone.label) for note in said)
    return render_to_string(
        "core/lists/row.html",
        {
            "item": item,
            "tone": tone,
            "tone_label": tone.label if tone and not is_said else "",
            "url": definition.item_url(item),
            "compact": definition.row_template,
            "cells": cells,
        },
    )


@register.simple_tag(takes_context=True)
def list_card(context: Any, definition: ListDefinition, item: Any) -> SafeString:
    return render_card(definition, item, context["request"].user)


def render_card(definition: ListDefinition, item: Any, user: Any) -> SafeString:
    return render_to_string(
        definition.card_template,
        {
            "item": item,
            "tone": definition.tone(item),
            "url": definition.item_url(item),
            **definition.card_extra(item, user),
        },
    )


@register.filter
def money(value: Decimal | None) -> str:
    return "–" if value is None else trimmed(value, 2)


@register.filter
def number(value: Decimal | None) -> str:
    return format_number(value)


@register.filter
def printed(value: Decimal | None) -> str:
    """Số trên giấy: thiếu thì để trống cho người ta ghi tay."""
    return "" if value is None else trimmed(Decimal(value), 3)


@register.filter
def pair(left: Iterable[Any], right: Iterable[Any]) -> list[tuple[Any, Any]]:
    return list(zip(left, right, strict=True))


@register.filter
def as_json(value: Any) -> str:
    """Để trong thuộc tính data-*; template tự thoát ký tự đặc biệt."""
    return json.dumps(value, ensure_ascii=False)
