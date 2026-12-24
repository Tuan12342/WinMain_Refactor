"""Bảng làm việc: mỗi ô là một `SavedFilter` được ghim, chạy theo phạm vi của người xem."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction

from .lists.bars import bars_of
from .lists.definition import ListDefinition, find_list
from .lists.state import ListState
from .models import SavedFilter

MAX_TILES = 12
TILE_ROWS = 5


@dataclass(frozen=True)
class DefaultTile:
    name: str
    list_key: str
    params: dict[str, list[str]] = field(default_factory=dict)
    condition: Callable[[Any], bool] = lambda user: True
    """Chỉ tạo cho người thoả điều kiện này (và xem được danh sách)."""


_defaults: list[DefaultTile] = []


def register_default_tile(*tiles: DefaultTile) -> None:
    _defaults.extend(tiles)


def pinned(user: Any) -> list[tuple[SavedFilter, ListDefinition]]:
    """Các ô người này còn xem được, theo thứ tự họ xếp."""
    saved = SavedFilter.objects.visible_to(user).filter(is_pinned=True).order_by("pin_order", "pk")
    found = ((item, find_list(item.list_key)) for item in saved)
    return [(item, each) for item, each in found if each is not None and each.allows(user)]


def ensure_defaults(user: Any) -> None:
    """Thêm mỗi ô mặc định đúng một lần, khi người dùng bắt đầu đủ quyền thấy nó.

    Bỏ ghim rồi thì ô không tự quay lại; được cấp thêm quyền thì ô mới vẫn tới.
    """
    allowed = [
        tile
        for tile in _defaults
        if tile.name not in user.offered_tiles
        and (definition := find_list(tile.list_key))
        and definition.allows(user)
        and tile.condition(user)
    ]
    if allowed:
        _add_defaults(user, allowed)


@transaction.atomic
def _add_defaults(user: Any, allowed: list[DefaultTile]) -> None:
    owner: Any = get_user_model().objects.select_for_update().get(pk=user.pk)
    # Hai tab mở cùng lúc: tab sau thấy ô đã được thêm.
    missing = [tile for tile in allowed if tile.name not in owner.offered_tiles]
    for order, tile in enumerate(missing, start=_next_order(owner)):
        saved, _ = SavedFilter.objects.get_or_create(
            user=owner, list_key=tile.list_key, name=tile.name, defaults={"params": tile.params}
        )
        if not saved.is_pinned:
            saved.is_pinned, saved.pin_order = True, order
            saved.save(update_fields=["is_pinned", "pin_order"])
    owner.offered_tiles = [*owner.offered_tiles, *(tile.name for tile in missing)]
    owner.save(update_fields=["offered_tiles"])


def _next_order(user: Any) -> int:
    mine = SavedFilter.objects.filter(user=user, is_pinned=True)
    last = mine.order_by("-pin_order").values_list("pin_order", flat=True).first()
    return 0 if last is None else last + 1


@transaction.atomic
def pin(saved: SavedFilter, display: str) -> None:
    """Ghim, hoặc đổi cách hiện của ô đã ghim."""
    definition = find_list(saved.list_key)
    if definition is None or display not in displays(definition):
        raise ValidationError("Danh sách này không hiện được theo cách đã chọn.")
    owner = get_user_model().objects.select_for_update().get(pk=saved.user_id)
    if not saved.is_pinned:
        # Chỉ đếm ô đang thấy: ô của danh sách hết quyền xem thì không tự bỏ ghim được.
        if len(pinned(owner)) >= MAX_TILES:
            raise ValidationError(f"Bảng làm việc có tối đa {MAX_TILES} ô. Bỏ ghim một ô trước.")
        saved.pin_order = _next_order(owner)
    saved.is_pinned, saved.pin_display = True, display
    saved.save(update_fields=["is_pinned", "pin_order", "pin_display"])


def unpin(saved: SavedFilter) -> None:
    saved.is_pinned = False
    saved.save(update_fields=["is_pinned"])


@transaction.atomic
def move(saved: SavedFilter, step: int, user: Any) -> None:
    """Đổi chỗ với ô liền kề đang thấy; đánh số lại để không còn hai ô cùng thứ tự."""
    get_user_model().objects.select_for_update().get(pk=user.pk)
    tiles = [item for item, _ in pinned(user)]
    place = next((index for index, item in enumerate(tiles) if item.pk == saved.pk), None)
    if place is None or not 0 <= place + step < len(tiles):
        return
    tiles[place], tiles[place + step] = tiles[place + step], tiles[place]
    for order, item in enumerate(tiles):
        item.pin_order = order
    SavedFilter.objects.bulk_update(tiles, ["pin_order"])


def displays(definition: ListDefinition) -> dict[str, str]:
    """Các cách hiện dùng được cho danh sách này."""
    every = {str(value): str(label) for value, label in SavedFilter.Display.choices}
    if not definition.chart_group:
        del every[SavedFilter.Display.CHART]
    return every


def tiles(user: Any) -> list[dict[str, Any]]:
    return [tile(saved, definition, user) for saved, definition in pinned(user)]


def tile(saved: SavedFilter, definition: ListDefinition, user: Any) -> dict[str, Any]:
    state = ListState.of_saved(saved, user)
    items = state.queryset()
    usable = displays(definition)
    found: dict[str, Any] = {
        "saved": saved,
        "definition": definition,
        # Giá trị không còn dùng được vẫn nằm trên URL, để trang danh sách nói rõ.
        "url": state.url(**state.rejected),
        "ignored": state.ignored,
        "displays": usable,
        "display": saved.pin_display if saved.pin_display in usable else "list",
        "total": items.count(),
    }
    if found["display"] == SavedFilter.Display.LIST:
        found["rows"] = [
            {
                "item": item,
                "url": definition.item_url(item),
                "tone": definition.tone(item),
                "text": definition.columns_for(user)[0].value(item),
            }
            for item in state.ordered(definition.for_display(items))[:TILE_ROWS]
        ]
    elif found["display"] == SavedFilter.Display.CHART and found["total"]:
        found |= bars_of(state, items)
        # Trang biểu đồ có bảng số liệu cho người không xem được hình.
        found["figures_url"] = state.url(**{"view": "chart", **state.rejected})
    return found
