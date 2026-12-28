"""Tab trên đầu danh sách. Mỗi tab là một bộ lọc sẵn; bấm tab thì thay tab, giữ điều kiện khác."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from django.db.models import Count

from .table import QuickTab

if TYPE_CHECKING:
    from .state import ListState


@dataclass(frozen=True)
class TabLink:
    label: str
    url: str
    count: int
    is_current: bool
    is_alert: bool


def offered_tabs(state: ListState) -> dict[str, QuickTab]:
    tabs = state.definition.quick_tabs
    return {key: tab for key, tab in tabs.items() if tab.offered(state.user)}


def current_tab(state: ListState) -> str | None:
    """Khoá của tab đang chọn; rỗng là Tất cả, None khi đang lọc theo nhiều tab cùng lúc."""
    chosen = [key for key in state.presets if key in offered_tabs(state)]
    if len(chosen) > 1:
        return None
    return chosen[0] if chosen else ""


def tabs_of(state: ListState) -> list[TabLink]:
    """Số trên tab tính theo các bộ lọc đang bật, nên bằng số dòng sẽ thấy khi bấm."""
    offered = offered_tabs(state)
    if not offered:
        return []
    others = [key for key in state.presets if key not in offered]
    presets = state.definition.presets
    counts = state.queryset(presets=others).aggregate(
        tab_=Count("pk"),
        **{f"tab_{key}": Count("pk", filter=presets[key].condition(state.user)) for key in offered},
    )
    current = current_tab(state)
    every = {"": QuickTab("Tất cả"), **offered}
    return [
        TabLink(
            label=tab.label,
            url=state.url(preset=[*others, key]),
            count=counts[f"tab_{key}"],
            is_current=key == current,
            is_alert=tab.is_alert and counts[f"tab_{key}"] > 0,
        )
        for key, tab in every.items()
    ]
