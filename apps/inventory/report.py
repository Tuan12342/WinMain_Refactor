"""Đọc báo cáo "Subinventory Quantity Report" của Oracle ERP (file chữ, cột cố định).

Dòng nào lạ thì dừng, không bỏ qua: thiếu một dòng là vật tư đó bị coi như hết tồn.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from django.utils import timezone

MAX_BYTES = 2 * 1024 * 1024
"""Trang xác nhận gửi lại nội dung trong form, mà Django chỉ nhận form tới 2,5 MB."""
NAME, LOCATOR, UOM, QUANTITY = 33, 84, 114, 117
"""Cột bắt đầu của từng phần trong một dòng vật tư."""
TITLE = re.compile(r"^(\S{1,16}) - .*Report Date:\s*(\d{1,2})-([A-Z]{3})-(\d{4}) (\d{2}):(\d{2})$")
WAREHOUSE = re.compile(r"^Subinventory: (\S{1,32})\s+Description: ?(.*)$")
ITEM = re.compile(r"^  \d[\d.]*\s")
AMOUNT = re.compile(r"^-?\d{1,12},\d{3}$")
OLD_CODE = re.compile(
    r"\(\s*(CT(?:\s*\d){2}(?:\s*[0-9A-Z]){1,3}(?:\s*\d){3,5})(?![0-9A-Z])[^()]*\)?", re.IGNORECASE
)
"""Ví dụ (CT09404031), (CT168X1016). Tên dài bị xuống dòng thì mã có thể bị chen dấu cách hoặc mất
ngoặc đóng. Phải đúng dạng: nhận nhầm chữ khác thành mã sẽ gộp hai vật tư làm một."""
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


class ReportProblem(Exception):
    """Báo cáo không dùng được; thông báo hiện thẳng cho người dùng."""


@dataclass
class Line:
    warehouse: str
    erp_code: str
    text: str
    uom: str
    quantity: Decimal

    @property
    def old_code(self) -> str:
        """Mã vật tư của web, ERP ghi trong ngoặc ở cuối tên."""
        found = OLD_CODE.findall(self.text)
        return "".join(found[-1].split()).upper() if found else ""

    @property
    def name(self) -> str:
        return " ".join(OLD_CODE.sub(" ", self.text).split()) or self.erp_code


@dataclass
class Report:
    organization: str = ""
    reported_at: datetime | None = None
    warehouses: dict[str, str] = field(default_factory=dict)
    lines: dict[tuple[str, str], Line] = field(default_factory=dict)


def read_upload(upload: Any) -> str:
    if upload.size > MAX_BYTES:
        raise ReportProblem("File quá 2 MB.")
    try:
        return str(upload.read().decode("utf-8-sig"))
    except UnicodeDecodeError as error:
        raise ReportProblem("File không phải UTF-8.") from error


def read_report(text: str) -> Report:
    report, pages = Report(), []
    warehouse, last, ended = "", None, False
    for number, raw in enumerate(text.split("\n"), start=1):
        line = raw.strip("\r\f").rstrip()
        words = line.strip()
        if not words or words.startswith(("Item  ", "-----")):
            continue
        if ended:
            raise ReportProblem(f"Dòng {number}: còn nội dung sau dòng kết thúc báo cáo.")
        if title := TITLE.match(words):
            read_title(report, title, number)
        elif "Subinventory Quantity Report" in words:
            pages.append(words.rpartition("Page:")[2].strip())
        elif found := WAREHOUSE.match(words):
            # Sang trang thì tên kho in lại; tên vật tư có thể còn dở ở trang trước.
            if found[1] != warehouse:
                warehouse, last = found[1], None
            report.warehouses[warehouse] = " ".join(found[2].split())[:255]
        elif "End of Report" in words:
            ended = True
        elif warehouse and ITEM.match(line):
            last = add_line(report, warehouse, line, number)
        elif last is not None and line.startswith(" " * NAME) and len(line) <= LOCATOR:
            last.text += f" {words}"
        else:
            raise ReportProblem(f"Dòng {number} không đúng mẫu báo cáo: “{words[:60]}”.")
    if not report.lines or report.reported_at is None:
        raise ReportProblem("Đây không phải báo cáo tồn kho (Subinventory Quantity Report).")
    if not ended or pages != [str(page) for page in range(1, len(pages) + 1)]:
        raise ReportProblem("Báo cáo bị thiếu trang hoặc thiếu phần cuối. Xuất lại từ ERP.")
    return report


def read_title(report: Report, title: re.Match[str], number: int) -> None:
    organization, day, month, year, hour, minute = title.groups()
    try:
        moment = datetime(int(year), MONTHS.index(month) + 1, int(day), int(hour), int(minute))
    except ValueError as error:
        raise ReportProblem(f"Dòng {number}: ngày của báo cáo không đúng.") from error
    reported_at = timezone.make_aware(moment)
    # Ngày ở tương lai mà được nạp thì mọi báo cáo sau đó bị coi là cũ hơn.
    if moment.year < 2000 or reported_at > timezone.now() + timedelta(days=1):
        raise ReportProblem(f"Dòng {number}: ngày của báo cáo là {moment:%d-%m-%Y}, không hợp lý.")
    if report.reported_at not in (None, reported_at) or report.organization not in (
        "",
        organization,
    ):
        raise ReportProblem(f"Dòng {number}: file gộp nhiều báo cáo. Nạp từng báo cáo một.")
    report.organization, report.reported_at = organization, reported_at


def add_line(report: Report, warehouse: str, line: str, number: int) -> Line:
    code, uom, amount = line[:NAME].strip(), line[UOM:QUANTITY].strip(), line[QUANTITY:].strip()
    if not uom or not AMOUNT.match(amount) or " " in code:
        raise ReportProblem(f"Dòng {number}: không đọc được đơn vị tính hoặc số lượng.")
    quantity = Decimal(amount.replace(",", "."))
    if known := report.lines.get((warehouse, code)):
        # Cùng vật tư nằm ở nhiều vị trí trong một kho: web chỉ giữ tổng của kho.
        if known.uom != uom:
            raise ReportProblem(f"Dòng {number}: mã {code} có hai đơn vị tính.")
        known.quantity += quantity
        return Line(warehouse, code, "", uom, quantity)
    added = Line(warehouse, code, line[NAME:LOCATOR].strip(), uom, quantity)
    report.lines[warehouse, code] = added
    return added
