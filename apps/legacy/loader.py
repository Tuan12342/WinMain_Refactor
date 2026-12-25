"""Ghi nhiều dòng một lượt. Khoá là `legacy_id`: đã có thì cập nhật, chưa có thì thêm."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from .context import Context
from .source import Row
from .tables import Table

BATCH = 1000
Derive = Callable[[Row, dict[str, Any]], None]


def upsert(model: Any, items: list[Any], columns: Iterable[str], unique: list[str]) -> None:
    model._base_manager.bulk_create(
        items,
        batch_size=BATCH,
        update_conflicts=True,
        unique_fields=unique,
        update_fields=sorted(set(columns) - set(unique)),
    )


def prepare(context: Context, table: Table, derive: Derive | None) -> dict[int, dict[str, Any]]:
    """id (đã cộng `offset`) → giá trị của mọi cột. Lệnh đối chiếu so DB với các giá trị này."""
    prepared = {}
    for pk, row in context.source.rows(table.legacy).items():
        values = context.values(table, row)
        if derive is not None:
            derive(row, values)
        prepared[pk + table.offset] = values
    return prepared


def load(context: Context, table: Table, derive: Derive | None = None) -> None:
    prepared = prepare(context, table, derive)
    if not prepared:
        return
    rows = {pk + table.offset: row for pk, row in context.source.rows(table.legacy).items()}
    audits = {pk: context.audit(row) for pk, row in rows.items()}
    items = [
        table.target(legacy_id=pk, created_by_id=audits[pk][2], **values)
        for pk, values in prepared.items()
    ]
    columns = names_of(table.target, next(iter(prepared.values())))
    upsert(table.target, items, [*columns, "created_by"], ["legacy_id"])
    stamp(table.target, {pk: (created, updated) for pk, (created, updated, _) in audits.items()})
    context.forget(table.legacy)
    for name, column in table.links.items():
        wanted = {pk: context.many(table, row, column) for pk, row in rows.items()}
        replace_links(table.target, name, wanted)


def load_late(context: Context, table: Table) -> None:
    changed = []
    rows = context.source.rows(table.legacy)
    for item in table.target._base_manager.filter(legacy_id__in=rows):
        for name, value in late_values(context, table, rows[item.legacy_id]).items():
            setattr(item, name, value)
        changed.append(item)
    # `bulk_update` không đụng tới `updated_at`.
    table.target._base_manager.bulk_update(changed, list(table.late), batch_size=BATCH)


def late_values(context: Context, table: Table, row: Row) -> dict[str, Any]:
    return {
        table.target._meta.get_field(name).attname: context.link(table.legacy, row, column)
        for name, column in table.late.items()
    }


def names_of(model: Any, columns: Iterable[str]) -> list[str]:
    by_column = {field.attname: field.name for field in model._meta.concrete_fields}
    return [by_column[column] for column in columns]


def stamp(model: Any, audits: Mapping[int, tuple[Any, Any]]) -> None:
    """Giờ gốc của site cũ. Hai cột này tự lấy giờ hiện tại lúc thêm dòng, nên phải ghi lại sau."""
    changed = []
    for item in model._base_manager.filter(legacy_id__in=audits).only("pk", "legacy_id"):
        created, updated = audits[item.legacy_id]
        if created is not None:
            item.created_at, item.updated_at = created, updated
            changed.append(item)
    model._base_manager.bulk_update(changed, ["created_at", "updated_at"], batch_size=BATCH)


def replace_links(model: Any, name: str, wanted: Mapping[int, set[int]]) -> None:
    """Thay các liên kết nhiều-nhiều. `wanted`: id cũ → các khoá chính mới."""
    relation = model._meta.get_field(name)
    through = relation.remote_field.through
    mine, other = relation.m2m_field_name(), relation.m2m_reverse_field_name()
    rows = model._base_manager.filter(legacy_id__in=wanted)
    owners = dict(rows.values_list("legacy_id", "pk"))
    through._base_manager.filter(**{f"{mine}__in": owners.values()}).delete()
    through._base_manager.bulk_create(
        (
            through(**{f"{mine}_id": owners[old], f"{other}_id": pk})
            for old, pks in wanted.items()
            for pk in sorted(pks)
        ),
        batch_size=BATCH,
    )
