"""Bộ ghi Excel dùng chung cho mọi biểu mẫu: đầu trang, bảng, dòng tổng, ô ký, khổ giấy A4."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from tempfile import TemporaryFile
from typing import IO, Any

from django.conf import settings
from xlsxwriter import Workbook

from apps.core.lists.definition import Column
from apps.core.lists.export import write_cell

LOGO = settings.BASE_DIR / "static/img/report-logo.png"
A4 = 9
NUMBER_FORMATS = {"date": "dd-mm-yyyy", "datetime": "dd-mm-yyyy hh:mm", "money": "#,##0"}
WIDTHS = {"date": 12, "datetime": 17, "money": 15, "number": 11, "badge": 18, "text": 20}
WIDTHS_BY_PATH = {"code": 13, "asset.parent_name": 30, "parent_name": 34}
SIGN_HERE = "(Ký, họ tên)"


class ReportBook:
    """Ghi từ trên xuống: `constant_memory` không cho quay lại dòng đã ghi."""

    def __init__(self, sheet_name: str, widths: Sequence[float]) -> None:
        self.output = TemporaryFile()  # noqa: SIM115 (FileResponse đóng file sau khi gửi xong)
        self.book = Workbook(self.output, {"constant_memory": True})
        self.sheet = self.book.add_worksheet(sheet_name)
        self.sheet.set_landscape()
        self.sheet.set_paper(A4)
        self.sheet.set_margins(left=0.4, right=0.4, top=0.5, bottom=0.6)
        self.sheet.fit_to_pages(1, 0)
        self.sheet.set_footer("&RTrang &P/&N")
        for index, width in enumerate(widths):
            self.sheet.set_column(index, index, width)
        self.last = len(widths) - 1
        self.row = 0
        self.plain = self.style()
        self.title = self.style(bold=True, font_size=16, align="center")
        self.centered = self.style(align="center")
        self.head = self.style(
            bold=True,
            border=1,
            align="center",
            valign="vcenter",
            text_wrap=True,
            bg_color="#E0E0E0",
        )
        self.cells = {
            kind: self.style(border=1, text_wrap=True, num_format=NUMBER_FORMATS.get(kind, ""))
            for kind in WIDTHS
        }
        self.total = self.style(bold=True, border=1, num_format=NUMBER_FORMATS["money"])

    def style(self, **options: Any) -> Any:
        return self.book.add_format(
            {"font_name": "Arial", "font_size": 10, "valign": "top"} | options
        )

    def skip(self, count: int = 1) -> None:
        self.row += count

    def merged(self, first: int, last: int, text: str, style: Any) -> None:
        """Chỉ gộp trong một dòng, vì cách ghi từng dòng không cho gộp nhiều dòng."""
        if first == last:
            write_cell(self.sheet, self.row, first, text, style)
            return
        self.sheet.merge_range(self.row, first, self.row, last, "", style)
        write_cell(self.sheet, self.row, first, text, style)

    def heading(
        self, title: str, number: str = "", issue: str = "", national: bool = False
    ) -> None:
        self.sheet.insert_image(0, 0, str(LOGO), {"x_scale": 0.55, "y_scale": 0.55})
        side = self.last - 1
        lines: list[tuple[str, Any]] = [(title.upper(), self.title)]
        if national:
            lines = [
                ("CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM", self.style(bold=True, align="center")),
                ("Độc lập – Tự do – Hạnh phúc", self.centered),
                *lines,
            ]
        marks = [f"Ký hiệu: {number}", f"Lần ban hành: {issue}", "Ngày ban hành:"] if number else []
        for index in range(max(len(lines), len(marks), 3)):
            if index < len(lines):
                self.merged(2, side - 1 if marks else self.last, *lines[index])
            if index < len(marks):
                self.merged(side, self.last, marks[index], self.plain)
            self.skip()
        self.skip()

    def line(self, label: str, text: str) -> None:
        """Chữ dài tự tràn sang các ô trống bên phải."""
        write_cell(self.sheet, self.row, 0, f"{label}: {text}", self.plain)
        self.skip()

    def table_head(self, labels: Iterable[str], *, repeat: bool = False) -> None:
        for index, label in enumerate(labels):
            write_cell(self.sheet, self.row, index, label, self.head)
        if repeat:
            self.sheet.repeat_rows(self.row)
        self.skip()

    def table_row(self, values: Sequence[tuple[Any, str]]) -> None:
        for index, (value, kind) in enumerate(values):
            style = self.cells[kind]
            if value is None or value == "":
                self.sheet.write_blank(self.row, index, None, style)
            else:
                write_cell(self.sheet, self.row, index, value, style)
        self.skip()

    def total_row(self, columns: Sequence[Column], sums: dict[str, Any]) -> None:
        for index, column in enumerate(columns):
            value = sums.get(column.path, "Tổng:" if index == 0 else None)
            if value is None:
                self.sheet.write_blank(self.row, index, None, self.total)
            else:
                write_cell(self.sheet, self.row, index, value, self.total)
        self.skip()

    def signatures(self, names: Sequence[str]) -> None:
        """Mỗi người ký một phần bề ngang bằng nhau."""
        self.skip()
        count = len(names)
        step = (self.last + 1) / count
        self.merged(
            max(self.last - 3, 0),
            self.last,
            "Ngày ...... tháng ...... năm .........",
            self.centered,
        )
        self.skip()
        for style, texts in (
            (self.style(bold=True, align="center"), names),
            (self.centered, [SIGN_HERE] * count),
        ):
            for index, text in enumerate(texts):
                self.merged(round(index * step), round((index + 1) * step) - 1, text, style)
            self.skip()

    def close(self) -> IO[bytes]:
        self.book.close()
        self.output.seek(0)
        return self.output
