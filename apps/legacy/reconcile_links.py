"""Số liên kết khác trống của từng khoá ngoại: đếm thẳng ở dòng gốc và ở DB, không qua bước nạp."""

from __future__ import annotations

from collections.abc import Iterator

from .source import Source, link_id
from .tables import TABLES


def count_links(source: Source) -> Iterator[tuple[str, int, str]]:
    """(cột cũ → cột mới, số ở file xuất, số ở web mới). Chỗ lệch có lý do trong
    `import-issues.csv`."""
    for table in TABLES:
        rows = source.rows(table.legacy)
        ids = [pk + table.offset for pk in rows]
        stored = table.target._base_manager.filter(legacy_id__in=ids)
        for name, column in {**table.columns, **table.late}.items():
            if not table.target._meta.get_field(name).is_relation:
                continue
            expected = sum(link_id(row[column.source]) is not None for row in rows.values())
            found = stored.filter(**{f"{name}__isnull": False}).count()
            if expected or found:
                mark = "" if expected == found else f" (lệch {found - expected:+})"
                yield f"{table.legacy}.{column.source} → {name}", expected, f"{found}{mark}"
