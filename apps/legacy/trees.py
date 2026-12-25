"""Cây danh mục và cây tài sản."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

from django.db.models import CharField, F, Value
from django.db.models.functions import Cast, Concat

from apps.assets.models import SEPARATOR, Asset, AssetCategory, AssetClass

from .context import PLACE, PLACE_CODE, UNREADABLE, Context
from .source import Row, link_id
from .tables import ASSET


@dataclass
class Place:
    """Vị trí của một tài sản trong cây."""

    name: str
    children: list[Place] = field(default_factory=list)
    full_name: str = ""
    path: str = ""
    depth: int = 1


def parents_of(context: Context, model: str) -> dict[int, int | None]:
    """id → id cha. Cha không đọc được, hoặc các dòng trỏ vòng vào nhau, thì cha là 0."""
    rows = context.source.rows(model)
    parents: dict[int, int | None] = {}
    for pk, row in rows.items():
        parent = link_id(row["parent_id"])
        if parent is not None and parent not in rows:
            context.issue(UNREADABLE, model, row, "parent_id", f"Đưa vào “{PLACE}”")
            parent = 0
        parents[pk] = parent
    for pk in rows:
        seen, current = {pk}, parents[pk]
        while current:
            if current in seen:
                context.issue("Cha con trỏ vòng", model, rows[pk], "parent_id", "Tách khỏi vòng")
                parents[pk] = 0
                break
            seen.add(current)
            current = parents[current]
    return parents


def place_assets(context: Context) -> dict[int, Place]:
    """Dựng cả cây trong bộ nhớ: thêm từng nút bằng treebeard thì mỗi nút tốn nhiều câu hỏi DB."""
    rows = context.source.rows("cmms.asset")
    parents = parents_of(context, "cmms.asset")
    places = {pk: Place(asset_name(context, row)) for pk, row in rows.items()}
    unknown = Place(PLACE)
    roots: list[Place] = []
    for pk, parent in parents.items():
        siblings = roots if parent is None else (places[parent] if parent else unknown).children
        siblings.append(places[pk])
    if unknown.children:
        _ = context.unknown_place
    if unknown.children or Asset.objects.filter(legacy_id=None, code=PLACE_CODE).exists():
        roots.append(unknown)
    walk(roots, "", "", 1)
    return places | {0: unknown}


def asset_name(context: Context, row: Row) -> str:
    return context.fit(ASSET, row, "name", str(row["name"] or "").strip(), "name")


def walk(siblings: list[Place], path: str, prefix: str, depth: int) -> None:
    for step, place in enumerate(siblings, 1):
        place.path = Asset._get_path(path, depth, step)
        place.full_name = prefix + place.name
        place.depth = depth
        walk(place.children, place.path, place.full_name + SEPARATOR, depth + 1)


def clear_paths() -> None:
    """Nạp lại có thể đổi chỗ các nhánh; đường dẫn là duy nhất nên phải dọn chỗ trước khi ghi."""
    Asset.objects.order_by().update(path=Concat(Value("~"), Cast(F("pk"), CharField())))


def settle_unknown_place(place: Place) -> None:
    """Đường dẫn cuối cùng của vị trí “Chưa xác định”; các tài sản khác đã ghi cùng lúc nạp."""
    if place.path:
        Asset.objects.filter(legacy_id=None, code=PLACE_CODE).update(
            path=place.path, depth=place.depth, numchild=len(place.children)
        )


def load_categories(context: Context) -> None:
    rows = context.source.rows("cmms.asset.category")
    parents = parents_of(context, "cmms.asset.category")
    nodes: dict[int, AssetCategory] = {}
    for pk in parents_first(parents):
        row = rows[pk]
        name = str(row["name"] or "").strip()[:128]
        parent = nodes.get(parents[pk] or 0)
        found = AssetCategory.objects.filter(legacy_id=pk).first()
        if found is None and not parents[pk]:
            # Ba gốc do migration tạo sẵn: khớp theo mã hệ thống, giữ tên của web mới.
            root = AssetCategory.objects.filter(depth=1, sys_code=row["sys_code"] or 0)
            found = root.filter(legacy_id=None).first()
        if found is None or not found.is_root():
            if parent is None:
                context.issue("Danh mục không có gốc", "cmms.asset.category", row, "parent_id",
                              "Đưa vào Thiết bị")  # fmt: skip
                parent = AssetCategory.objects.get(depth=1, sys_code=AssetClass.EQUIPMENT)
            found = place_category(found, parent, name)
        found.legacy_id = pk
        found.save(update_fields=["legacy_id"])
        nodes[pk] = AssetCategory.objects.get(pk=found.pk)
        created, updated, _ = context.audit(row)
        if created is not None:
            AssetCategory.objects.filter(pk=found.pk).update(created_at=created, updated_at=updated)
    context.forget("cmms.asset.category")


def place_category(found: AssetCategory | None, parent: AssetCategory, name: str) -> AssetCategory:
    # Đọc lại: số con của nút cha đổi sau mỗi lần thêm.
    parent = AssetCategory.objects.get(pk=parent.pk)
    if found is None:
        found = AssetCategory(name=name, sys_code=parent.sys_code)
        AssetCategory.objects.add_child(parent, instance=found)
        return found
    if not found.is_child_of(parent):
        AssetCategory.objects.move(found, parent, "last-child")
        found = AssetCategory.objects.get(pk=found.pk)
    found.name, found.sys_code = name, parent.sys_code
    found.save(update_fields=["name", "sys_code"])
    return found


def parents_first(parents: dict[int, int | None]) -> Iterator[int]:
    children: dict[int, list[int]] = {}
    for pk, parent in parents.items():
        children.setdefault(parent or 0, []).append(pk)
    waiting = children.get(0, [])
    while waiting:
        yield from waiting
        waiting = [child for pk in waiting for child in children.get(pk, [])]
