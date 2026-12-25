"""Dựng file báo cáo tồn kho đúng cột như Oracle ERP in ra."""

from __future__ import annotations

HEADER = (
    "  Item                          Description                     Rev Locator   UOM  Quantity"
)


def item(code: str, text: str, uom: str, quantity: str) -> str:
    """Tên dài thì xuống dòng, thụt vào cột tên."""
    first, *rest = text.split("|")
    line = f"  {code:<31}{first:<51}{'':<30}{uom:<3}{quantity:>13}"
    return "\r\n".join([line, *(" " * 33 + more for more in rest), ""])


def report(
    warehouses: dict[tuple[str, str], list[str]],
    when: str = "22-DEC-2026 08:48",
    organization: str = "T01",
) -> str:
    pages = []
    for number, ((code, name), items) in enumerate(warehouses.items(), start=1):
        pages.append(
            "\r\n".join(
                [
                    f" {organization} - Kho vật tư          Report Date:  {when}",
                    " Sorted by Subinventory and Item   Subinventory Quantity Report"
                    f"        Page:                  {number}",
                    "",
                    f" Subinventory: {code}   Description: {name}",
                    "",
                    HEADER,
                    "  " + "-" * 60,
                    *items,
                ]
            )
        )
    return "\ufeff" + "\r\n\f".join(pages) + "\r\n   **** End of Report ****\r\n"
