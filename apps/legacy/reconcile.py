"""Tính lại từ file xuất xem DB phải có gì, rồi so với DB từng cột của từng bản ghi.

Không dùng kết quả của lệnh nạp. Chạy trước khi người dùng bắt đầu nhập: sau đó khác là đúng.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from django.db import transaction

from apps.accounts.models import User
from apps.accounts.roles import EXTRA_PERMISSIONS, GROUP_NAMES

from .checks import Check, compare, compare_sets
from .context import Context
from .loader import late_values, prepare
from .people import extra_names, role_names, user_values
from .reconcile_chatter import check_files, check_messages
from .reconcile_totals import check_totals
from .record_rules import rules_for
from .source import Source
from .tables import TABLES, Table


def reconcile(source: Source) -> tuple[list[Check], Context]:
    """Mọi thứ ghi trong lúc so (nếu DB thiếu bản ghi giữ chỗ) đều bị huỷ."""
    context = Context(source)
    with transaction.atomic():
        checks = [
            Check(f"Số dòng file xuất: {name}", table["count"], len(source.raw(name)))
            for name, table in source.manifest["tables"].items()
        ]
        if not source.manifest["trial"]:
            before = source.manifest["counts_before"].items()
            checks += [Check(f"Số dòng site cũ: {n}", c, len(source.raw(n))) for n, c in before]
        checks.append(check_users(context))
        for table in TABLES:
            checks += check_table(context, table)
        checks += check_messages(context)
        checks += check_files(context)
        checks += check_totals(context)
        transaction.set_rollback(True)
    return checks, context


def by_legacy_id(model: Any, columns: Iterable[str], among: Iterable[int]) -> dict[int, Any]:
    rows = model._base_manager.filter(legacy_id__in=list(among)).values("legacy_id", *columns)
    return {row.pop("legacy_id"): row for row in rows}


def check_table(context: Context, table: Table) -> list[Check]:
    rows = {pk + table.offset: row for pk, row in context.source.rows(table.legacy).items()}
    expected = prepare(context, table, rules_for(context, table.legacy))
    for pk, row in rows.items():
        expected[pk] |= late_values(context, table, row)
        created, updated, author = context.audit(row)
        expected[pk]["created_by_id"] = author
        if created is not None:
            expected[pk] |= {"created_at": created, "updated_at": updated}
    columns = {name for values in expected.values() for name in values}
    checks = [compare(table.legacy, expected, by_legacy_id(table.target, columns, rows))]
    for name, column in table.links.items():
        wanted = {
            (pk, other) for pk, row in rows.items() for other in context.many(table, row, column)
        }
        pairs = table.target._base_manager.filter(legacy_id__in=rows, **{f"{name}__isnull": False})
        found = set(pairs.values_list("legacy_id", name))
        checks.append(compare_sets(f"{table.legacy}.{column.source}", wanted, found))
    return checks


def check_users(context: Context) -> Check:
    rows = context.source.rows("res.users")
    expected: dict[int, Any] = {}
    actual: dict[int, Any] = {}
    for pk, row in rows.items():
        expected[pk] = user_values(row) | {"roles": role_names(row), "extras": extra_names(row)}
    extras = {extra.codename for extra in EXTRA_PERMISSIONS}
    for user in User.objects.filter(legacy_id__in=rows).prefetch_related(
        "groups", "user_permissions"
    ):
        pk = user.legacy_id or 0
        names = ("username", "last_name", "first_name", "email", "is_active")
        actual[pk] = {name: getattr(user, name) for name in names} | {
            "roles": {group.name for group in user.groups.all()} & set(GROUP_NAMES),
            "extras": {item.codename for item in user.user_permissions.all()} & extras,
        }
    return compare("res.users", expected, actual)
