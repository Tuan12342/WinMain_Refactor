"""Nạp toàn bộ, trong một transaction. Không gọi dịch vụ nào có thể sinh phiếu hay gửi email."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from io import StringIO

from django.core.management import call_command
from django.db import transaction

from apps.assets.services import lock_asset_tree
from apps.core.models import DocumentCounter, GeneralSetting
from apps.workorders.models import WorkOrder
from apps.workorders.services import COUNTER

from .context import Context
from .files import Files
from .guards import refuse_unsafe_db, release_unique
from .loader import load, load_late
from .messages import Messages
from .people import load_users
from .record_rules import AssetRules, rules_for
from .source import Source
from .tables import ASSET, PEOPLE, TABLES
from .trees import clear_paths, load_categories, settle_unknown_place

LOWEST_COUNTER = 5151
"""Số đã cấp cuối cùng thấy lúc khảo sát (WO2605151)."""
ORDER_CODE = re.compile(r"^WO\d{2}(\d{5})$")


class RolledBack(Exception):
    """Chạy thử xong thì huỷ mọi thứ vừa ghi."""


def run_import(source: Source, *, dry_run: bool, say: Callable[[str], None]) -> Context:
    context = Context(source)
    files = Files(context)
    try:
        with transaction.atomic():
            fill(context, files, say)
            if dry_run:
                raise RolledBack
    except RolledBack:
        files.discard()
    except BaseException:
        files.discard()
        raise
    return context


def fill(context: Context, files: Files, say: Callable[[str], None]) -> None:
    lock_asset_tree()
    refuse_unsafe_db(context.source)
    # Ghi lần đọc, sự kiện ở dưới không đi qua luật; tắt công tắc để bộ định thời cũng không chạy.
    GeneralSetting.objects.update_or_create(
        pk=GeneralSetting.ONLY_ID,
        defaults={"generation_enabled": False, "unit_of_time": unit_of_time(context.source)},
    )
    call_command("sync_roles", stdout=StringIO())
    load_users(context)
    load_categories(context)
    for table in TABLES:
        if table is ASSET:
            tree = AssetRules(context)
            clear_paths()
            load(context, table, tree)
            settle_unknown_place(tree.places[0])
        else:
            rules = rules_for(context, table.legacy)
            release_unique(table.legacy)
            load(context, table, rules)
        say(f"{table.legacy}: {len(context.source.rows(table.legacy))}")
        if table is PEOPLE[-1]:
            for person in PEOPLE:
                if person.late:
                    load_late(context, person)
    messages = Messages(context)
    messages.load()
    messages.load_followers()
    messages.load_notes()
    say(f"mail.message: {len(context.source.rows('mail.message'))}")
    files.load()
    set_counter()


def unit_of_time(source: Source) -> str:
    rows = list(source.rows("cmms.general.setting").values())
    chosen = rows[0]["unit_of_time"] if rows else ""
    units = GeneralSetting.TimeUnit
    return str(units.MINUTES if chosen == units.MINUTES else units.HOURS)


def order_numbers(codes: Iterable[str]) -> list[int]:
    return [int(match[1]) for code in codes if (match := ORDER_CODE.match(code))]


def set_counter() -> None:
    used = order_numbers(WorkOrder.objects.values_list("code", flat=True))
    counter, _ = DocumentCounter.objects.get_or_create(key=COUNTER)
    counter.last_value = max(LOWEST_COUNTER, counter.last_value, *used)
    counter.save()
