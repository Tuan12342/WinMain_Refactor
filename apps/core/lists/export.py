from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from tempfile import TemporaryFile
from typing import IO, Any

from django.db.models import QuerySet
from django.utils import timezone
from xlsxwriter import Workbook

from .definition import ListDefinition

CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FORMATS = {"date": "dd-mm-yyyy", "datetime": "dd-mm-yyyy hh:mm", "money": "#,##0.##"}
WIDTHS = {"date": 12, "datetime": 18, "money": 16, "number": 16, "badge": 28, "text": 28}
MAX_CELL_TEXT = 32767
CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def write_workbook(definition: ListDefinition, items: QuerySet[Any], user: Any) -> IO[bytes]:
    output = TemporaryFile()  # noqa: SIM115 (FileResponse đóng file sau khi gửi xong)
    # constant_memory: ghi từng dòng ra đĩa, bộ nhớ không tăng theo số dòng.
    book = Workbook(output, {"constant_memory": True})
    # Excel cấm các ký tự này trong tên trang tính và giới hạn 31 ký tự.
    sheet = book.add_worksheet(re.sub(r"[\[\]:*?/\\]", "-", definition.title)[:31])
    sheet.freeze_panes(1, 0)
    bold = book.add_format({"bold": True})
    formats = {kind: book.add_format({"num_format": code}) for kind, code in FORMATS.items()}
    columns = definition.columns_for(user)
    for index, column in enumerate(columns):
        sheet.set_column(index, index, WIDTHS[column.kind])
        sheet.write_string(0, index, column.label, bold)
    for row, item in enumerate(items.iterator(chunk_size=1000), start=1):
        for index, column in enumerate(columns):
            write_cell(sheet, row, index, column.value(item), formats.get(column.kind))
    book.close()
    output.seek(0)
    return output


def write_cell(sheet: Any, row: int, index: int, value: Any, style: Any) -> None:
    if value is None or value == "":
        return
    if isinstance(value, datetime):
        # Excel không có múi giờ.
        sheet.write_datetime(row, index, timezone.make_naive(value), style)
    elif isinstance(value, date):
        sheet.write_datetime(row, index, value, style)
    elif isinstance(value, Decimal | int | float):
        sheet.write_number(row, index, value, style)
    else:
        # Luôn ghi kiểu chuỗi: tên bắt đầu bằng `=` không được thành công thức.
        text = CONTROL_CHARACTERS.sub("", str(value))[:MAX_CELL_TEXT]
        sheet.write_string(row, index, text, style)
