from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import load_workbook
from pypdf import PdfReader

from tests.workorders.conftest import noon


def period(first: int = -500, last: int = 500, **extra: Any) -> dict[str, Any]:
    """Khoảng ngày đủ rộng cho mọi phiếu của `plant`."""
    return {
        "date_from": f"{noon(first):%Y-%m-%d}",
        "date_to": f"{noon(last):%Y-%m-%d}",
        **extra,
    }


def content(response: Any) -> bytes:
    assert response.status_code == 200, response
    return b"".join(response.streaming_content) if response.streaming else response.content


def sheet_rows(response: Any) -> list[list[Any]]:
    sheet = load_workbook(BytesIO(content(response))).active
    assert sheet is not None
    return [list(row) for row in sheet.iter_rows(values_only=True)]


def table_of(rows: list[list[Any]], first_label: str) -> tuple[list[Any], list[list[Any]]]:
    """Tiêu đề và các dòng của bảng có ô đầu là `first_label`, tới dòng trống hoặc dòng tổng."""
    start = next(index for index, row in enumerate(rows) if row[0] == first_label)
    head = [cell for cell in rows[start] if cell is not None]
    lines = []
    for row in rows[start + 1 :]:
        if all(cell is None for cell in row) or row[0] == "Tổng:":
            break
        lines.append(row[: len(head)])
    return head, lines


def pdf_text(response: Any) -> str:
    pages = PdfReader(BytesIO(response.content)).pages
    # Chữ xuống dòng ở chỗ khác nhau tuỳ bề rộng cột.
    return " ".join(" ".join(page.extract_text() for page in pages).split())


def font_names(response: Any) -> set[str]:
    names = set()
    for page in PdfReader(BytesIO(response.content)).pages:
        fonts: Any = page["/Resources"]["/Font"]  # type: ignore[index]
        names |= {str(font.get_object()["/BaseFont"]) for font in fonts.values()}
    return names
