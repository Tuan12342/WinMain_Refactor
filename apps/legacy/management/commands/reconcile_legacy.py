from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.legacy.checks import SHOWN, Check
from apps.legacy.dropped import dropped
from apps.legacy.reconcile import reconcile
from apps.legacy.reconcile_links import count_links
from apps.legacy.source import Source

from .import_legacy import open_source

REPORT_FILE = "reconcile-report.md"


class Command(BaseCommand):
    help = "So DB với file xuất của site cũ, từng cột của từng bản ghi. Không ghi gì vào DB."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("folder", type=Path, help="Thư mục đã dùng cho import_legacy.")

    def handle(self, *args: Any, **options: Any) -> None:
        source = open_source(options["folder"])
        checks, context = reconcile(source)
        extras = [
            *table("Liên kết khác trống", ["Cột", "File xuất", "Web mới"], count_links(source)),
            *table("Có ở site cũ, không nạp", ["Cột", "Số dòng", "Lý do"], dropped(context)),
        ]
        report = options["folder"] / REPORT_FILE
        report.write_text(render(checks, source, context.issues.counts(), extras), encoding="utf-8")
        failed = [check for check in checks if not check.passed]
        for check in failed:
            self.stdout.write(f"LỆCH {check.name}: {check.expected} ≠ {check.actual}")
            for line in check.wrong[:SHOWN]:
                self.stdout.write(f"  {line}")
        self.stdout.write(f"{len(checks) - len(failed)}/{len(checks)} mục khớp, ghi ở {report}")
        if failed:
            raise CommandError(f"{len(failed)} mục lệch.")


def table(title: str, header: list[str], rows: Iterable[Iterable[Any]]) -> list[str]:
    lines = ["", f"## {title}", "", f"| {' | '.join(header)} |", "|---" * len(header) + "|"]
    return [*lines, *(f"| {' | '.join(map(str, row))} |" for row in rows)]


def render(checks: list[Check], source: Source, issues: dict[str, int], extras: list[str]) -> str:
    """Chỉ có số lượng, id và tên cột."""
    lines = ["# Đối chiếu dữ liệu site cũ", "", f"Lượt xuất: {source.manifest['started_at']}", ""]
    if source.manifest["trial"]:
        lines += ["**Lượt xuất thử, thiếu dữ liệu.**", ""]
    lines += ["| Mục | File xuất | Web mới | Kết quả |", "|---|---:|---:|---|"]
    for check in checks:
        result = "Khớp" if check.passed else f"LỆCH ({len(check.wrong)})"
        lines.append(f"| {check.name} | {check.expected} | {check.actual} | {result} |")
    for check in checks:
        if check.wrong:
            lines += ["", f"## {check.name}", "", *(f"- {line}" for line in check.wrong[:SHOWN])]
            if len(check.wrong) > SHOWN:
                lines.append(f"- … và {len(check.wrong) - SHOWN} chỗ nữa")
    lines += ["", "## Không nạp", "", "| Bảng | Lý do | Số dòng |", "|---|---|---:|"]
    for model, skipped in sorted(source.skipped.items()):
        for reason, count in sorted(Counter(skipped.values()).items()):
            lines.append(f"| {model} | {reason} | {count} |")
    lines += ["", "## Nạp có sửa", "", "| Loại | Số chỗ |", "|---|---:|"]
    lines += [f"| {kind} | {count} |" for kind, count in issues.items()]
    return "\n".join([*lines, *extras, ""])
