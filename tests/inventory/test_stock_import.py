from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.catalogs.models import Part, Uom
from apps.inventory.models import StockItem, StockReport
from apps.inventory.report import ReportProblem, read_report
from apps.inventory.services import save_report
from apps.inventory.units import match_uoms
from tests.factories import UserFactory, grant_role

from .reports import item, report

pytestmark = pytest.mark.django_db
BEARINGS = ("T01.CT09", "Kho phụ tùng cơ")
OIL = ("T01.CT04", "Kho dầu mỡ")


def load(text: str, user: User) -> StockReport:
    return save_report(read_report(text.lstrip("\ufeff")), by=user)


def stock() -> dict[str, tuple[str, Decimal, str]]:
    items = StockItem.objects.select_related("part", "uom")
    return {i.erp_code: (i.part.code, i.quantity, i.uom.name) for i in items}


@pytest.fixture
def piece(db: None) -> Uom:
    return Uom.objects.create(name="Cái")


def test_import_links_by_old_code_and_adds_missing_parts(user: User, piece: Uom) -> None:
    known = Part.objects.create(code="CT09404031", name="Vòng bi", uom=piece)
    text = report(
        {
            BEARINGS: [
                item("030101.30001.1", "Vòng bi 6205 (CT0940|4031)", "CAI", "12,000"),
                item("030101.30002.1", "Gối đỡ (CT09404099)", "CAI", "20020,500"),
            ],
            OIL: [item("040601.30033.1", "Mỡ không có mã cũ", "KG", "-1,250")],
        }
    )
    saved = load(text, user)
    assert (saved.item_count, saved.new_part_count, saved.emptied_count) == (3, 2, 0)
    assert stock() == {
        "030101.30001.1": ("CT09404031", Decimal(12), "Cái"),
        "030101.30002.1": ("CT09404099", Decimal("20020.5"), "Cái"),
        "040601.30033.1": ("040601.30033.1", Decimal("-1.25"), "KG"),
    }
    known.refresh_from_db()
    assert known.name == "Vòng bi"
    assert Part.objects.get(code="CT09404099").name == "Gối đỡ"


def test_next_report_replaces_the_numbers(user: User, piece: Uom) -> None:
    rows = [
        item("1.1.1", "Bulông (CT09400001)", "CAI", "5,000"),
        item("1.1.2", "Đai ốc (CT09400002)", "CAI", "7,000"),
    ]
    load(report({BEARINGS: rows}), user)
    other = report({("K2.A", "Kho khác"): rows[:1]}, organization="K2")
    load(other, user)
    # Đổi mã trên web rồi thì lần sau vẫn nhận ra nhờ mã ERP.
    Part.objects.filter(code="CT09400001").update(code="MOI-1")
    later = report(
        {BEARINGS: [item("1.1.1", "Bulông (CT09400001)", "CAI", "3,000")]}, "23-DEC-2026 07:00"
    )
    saved = load(later, user)
    assert (saved.new_part_count, saved.emptied_count) == (0, 1)
    left = StockItem.objects.filter(warehouse__code=BEARINGS[0])
    assert dict(left.values_list("erp_code", "quantity")) == {"1.1.1": 3, "1.1.2": 0}
    assert StockItem.objects.get(warehouse__code="K2.A").quantity == 5
    with pytest.raises(ReportProblem, match="cũ hơn"):
        load(report({BEARINGS: rows}), user)


def test_two_erp_codes_can_share_one_part(user: User, piece: Uom) -> None:
    rows = [
        item("1.1.1", "Lọc dầu (CT11402514)", "CAI", "1,000"),
        item("1.1.2", "Lọc dầu loại 2 (CT11402514)", "CAI", "2,000"),
    ]
    load(report({BEARINGS: rows}), user)
    assert Part.objects.get(code="CT11402514").stock_items.count() == 2


def test_same_item_in_two_locations_is_summed(user: User, piece: Uom) -> None:
    rows = [
        item("1.1.1", "Lọc dầu|dài (CT11402514)", "CAI", "1,000"),
        item("1.1.1", "Lọc dầu|dài (CT11402514)", "CAI", "2,000"),
    ]
    lines = read_report(report({BEARINGS: rows}).lstrip("\ufeff")).lines
    assert [(line.name, line.quantity) for line in lines.values()] == [("Lọc dầu dài", Decimal(3))]


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("**** End of Report ****", ""),
        ("Page:                  1", "Page:                  2"),
        ("5,000", "5.000"),
        ("  1.1.1", "  X.1.1"),
        ("22-DEC-2026", "32-DEC-2026"),
        ("22-DEC-2026", "22-DEC-2062"),
        ("22-DEC-2026", "22-DEC-1026"),
        ("5,000", "1234567890123,000"),
        ("Subinventory", "Khác"),
    ],
)
def test_damaged_report_is_refused(old: str, new: str) -> None:
    text = report({BEARINGS: [item("1.1.1", "Bulông (CT09400001)", "CAI", "5,000")]})
    assert old in text
    with pytest.raises(ReportProblem):
        read_report(text.lstrip("\ufeff").replace(old, new))


def test_page_previews_then_saves_once(client: Client, admin: User, piece: Uom) -> None:
    client.force_login(admin)
    url = reverse("inventory:import")
    text = report({BEARINGS: [item("1.1.1", "Bulông (CT09400001)", "CAI", "5,000")]})
    upload = SimpleUploadedFile("t01.txt", text.encode())
    preview = client.post(url, {"file": upload})
    assert "1 vật tư chưa có" in preview.content.decode()
    assert not StockItem.objects.exists()
    form: dict[str, Any] = {k: preview.context[k] for k in ("content", "token")}
    done = client.post(url, form, follow=True)
    assert "Bulông" in done.content.decode()
    assert StockReport.objects.count() == 1
    assert "hết hạn" in client.post(url, form).content.decode()
    assert StockReport.objects.count() == 1


@pytest.mark.usefixtures("roles")
def test_only_admin_imports_but_everyone_sees(client: Client, user: User, piece: Uom) -> None:
    load(report({BEARINGS: [item("1.1.1", "Bulông (CT09400001)", "CAI", "5,000")]}), user)
    client.force_login(grant_role(UserFactory.create(), "maintenance_manager"))
    assert client.get(reverse("inventory:import")).status_code == 403
    page = client.get(reverse("core:list", args=["stock"]) + "?preset=in-stock")
    assert "Bulông" in page.content.decode()
    client.force_login(UserFactory.create())
    assert client.get(reverse("core:list", args=["stock"])).status_code == 403


def test_wrong_file_is_explained(client: Client, admin: User) -> None:
    client.force_login(admin)
    for body in (b"a,b,c\n1,2,3", "Kho".encode("utf-16"), b""):
        page = client.post(reverse("inventory:import"), {"file": SimpleUploadedFile("x", body)})
        assert page.context["plan"] is None
        assert page.context["problem"] or page.context["form"].errors


@pytest.mark.parametrize(
    ("text", "code", "name"),
    [
        ("Trục bơm (CT CHINH)", "", "Trục bơm (CT CHINH)"),
        ("Vòng bi (CT09404031 SKF)", "CT09404031", "Vòng bi"),
        ("Vòng bi (ct0940|4031", "CT09404031", "Vòng bi"),
        ("Phớt (CT1142Y033)", "CT1142Y033", "Phớt"),
        ("Phớt (8C3840) (CT168X1016)", "CT168X1016", "Phớt (8C3840)"),
    ],
)
def test_old_code_must_have_the_real_shape(text: str, code: str, name: str) -> None:
    lines = read_report(report({BEARINGS: [item("1.1.1", text, "CAI", "1,000")]}).lstrip("\ufeff"))
    line = lines.lines[BEARINGS[0], "1.1.1"]
    assert (line.old_code, line.name) == (code, name)


def test_name_may_continue_on_the_next_page() -> None:
    row = item("1.1.1", "Lọc dầu|loại dài (CT11402514)", "CAI", "1,000")
    first, rest = row.split("\r\n", 1)
    text = report({BEARINGS: [first]}).replace("   **** End of Report ****\r\n", "")
    more = (
        report({BEARINGS: [rest]}).lstrip("\ufeff").replace("Page:                  1", "Page: 2")
    )
    (line,) = read_report((text + more).lstrip("\ufeff")).lines.values()
    assert line.name == "Lọc dầu loại dài"


def test_warehouse_of_another_organization_is_refused(user: User, piece: Uom) -> None:
    rows = [item("1.1.1", "Bulông (CT09400001)", "CAI", "5,000")]
    load(report({BEARINGS: rows}), user)
    with pytest.raises(ReportProblem, match="đang thuộc đơn vị T01"):
        load(report({BEARINGS: rows}, organization="K2"), user)


def test_units_match_by_exact_name_first(piece: Uom) -> None:
    square = Uom.objects.create(name="Mét vuông")
    Part.objects.create(name="Tôn", uom=square)
    metre = Uom.objects.create(name="Mét")
    sheet = Uom.objects.create(name="Tấm")
    found = match_uoms({"M", "TAM", "CAI", "XYZ", "SO"})
    assert found == {"M": metre, "TAM": sheet, "CAI": piece, "XYZ": None, "SO": None}
