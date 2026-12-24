from __future__ import annotations

from typing import IO, Any

from django.db.models import QuerySet
from django.utils import timezone

from .definitions import Report
from .workbook import WIDTHS, WIDTHS_BY_PATH, ReportBook


def write_report(
    report: Report, items: QuerySet[Any], conditions: list[tuple[str, str]], left_out: str
) -> IO[bytes]:
    widths = [WIDTHS_BY_PATH.get(each.path, WIDTHS[each.kind]) for each in report.columns]
    if report.numbered:
        widths.insert(0, 6)
    book = ReportBook(report.number or "Báo cáo", widths)
    book.heading(report.title, report.number, report.issue, report.national)
    if report.national:
        book.line("Ngày báo cáo", f"{timezone.localdate():%d-%m-%Y}")
    for label, text in conditions:
        book.line(label, text)
    if left_out:
        book.line("Ghi chú", left_out)
    book.skip()
    labels = [column.label for column in report.columns]
    book.table_head(["STT", *labels] if report.numbered else labels, repeat=True)
    for number, item in enumerate(items.iterator(chunk_size=1000), start=1):
        values = [(column.value(item), column.kind) for column in report.columns]
        book.table_row([(number, "number"), *values] if report.numbered else list(values))
    if report.totals:
        book.total_row(report.columns, report.sums(items))
    if report.signatures:
        book.signatures(report.signatures)
    return book.close()
