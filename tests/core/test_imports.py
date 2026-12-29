from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client

from apps.accounts.models import Department, Employee, User
from apps.assets.models import Asset
from apps.catalogs.models import Part, Uom
from apps.core.crud.definition import all_definitions
from apps.core.imports import receipts
from apps.core.imports.parsing import MAX_BYTES, MAX_ROWS
from apps.core.imports.spec import find_import
from apps.workorders.models import WorkOrder
from apps.workorders.statuses import Status
from tests.factories import UserFactory, grant_role, make_asset, make_site

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-070")]


def upload(client: Client, key: str, text: str | bytes) -> Any:
    data = text.encode("utf-8-sig") if isinstance(text, str) else text
    return client.post(f"/import/{key}/", {"file": SimpleUploadedFile("x.csv", data)})


def confirm(client: Client, key: str, text: str, token: str | None = None) -> Any:
    """Xem trước rồi xác nhận, như người dùng làm."""
    if token is None:
        token = upload(client, key, text).context["token"]
    return client.post(f"/import/{key}/", {"content": text, "token": token})


@pytest.fixture
def signed_in(client: Client, admin: User) -> Client:
    client.force_login(admin)
    return client


def test_preview_then_confirm(signed_in: Client, admin: User) -> None:
    Uom.objects.create(name="Cái")
    text = "Mã;Tên;ĐVT;Giá;Đang dùng\nVB1;Vòng bi 6205;cái;150000.5;Không\n;Dầu 46;;;\n"
    page = upload(signed_in, "parts", text)
    assert "2 dòng hợp lệ" in page.content.decode()
    assert not Part.objects.exists()
    assert confirm(signed_in, "parts", text).status_code == 302
    bearing, oil = Part.objects.order_by("pk")
    assert (bearing.code, str(bearing.uom), bearing.active) == ("VB1", "Cái", False)
    assert str(bearing.price) == "150000.50"
    assert (oil.active, str(oil.price), oil.created_by) == (True, "0.00", admin)


def test_errors_are_listed_per_row_and_nothing_is_saved(signed_in: Client) -> None:
    Uom.objects.create(name="Lít")
    Uom.objects.create(name="lít")
    text = "Tên,ĐVT,Giá\nTốt,,1\n,,1\nX,Thùng,-5\nY,Lít,abc\nZ,,1,thừa\n"
    page = upload(signed_in, "parts", text)
    errors = [row.errors for row in page.context["table"].rows]
    assert errors[0] == []
    assert len(errors[1]) == 1
    assert any("không tìm thấy “Thùng”" in message for message in errors[2])
    assert any(message.startswith("Giá") for message in errors[2])
    assert any("có 2 mục" in message for message in errors[3])
    assert errors[4] == ["Dòng có nhiều ô hơn dòng tiêu đề."]
    # Sửa thân request để bỏ qua bước xem trước cũng không ghi được.
    assert confirm(signed_in, "parts", text).status_code == 200
    assert not Part.objects.exists()


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "trống"),
        ("Tên\n", "ít nhất một dòng"),
        ("Tên,Lạ\nA,B\n", "Không có cột: Lạ"),
        ("Mã\nA\n", "Thiếu cột bắt buộc: Tên"),
        ("Tên,Tên\nA,B\n", "trùng tên"),
        ("Tên\nĐộng cơ\n".encode("utf-16"), "không phải UTF-8"),
        ("Tên\nA\0B\n", "không hợp lệ"),
        ('Tên\n"A\n', "ngoặc kép"),
        ("Tên\n" + "A\n" * (MAX_ROWS + 1), f"hơn {MAX_ROWS} dòng"),
        (b"T" * (MAX_BYTES + 1), "quá 1 MB"),
    ],
)
def test_unreadable_file(signed_in: Client, data: str | bytes, message: str) -> None:
    page = upload(signed_in, "parts", data)
    assert page.status_code == 200
    assert message in page.content.decode()
    assert not Part.objects.exists()


def test_import_employees_and_manager(signed_in: Client) -> None:
    Department.objects.create(name="Cơ điện")
    Employee.objects.create(name="Trưởng ca", code="TC")
    text = "Tên\tPhòng/ban\tQuản lý\nNguyễn Quỹ\tCơ điện\tTC\n"
    assert confirm(signed_in, "employees", text).status_code == 302
    created = Employee.objects.get(name="Nguyễn Quỹ")
    assert (str(created.department), str(created.manager)) == ("Cơ điện", "Trưởng ca")


def test_import_assets_builds_tree_inside_site(client: Client, roles: None) -> None:
    user = grant_role(UserFactory.create(), "asset_staff")
    root = make_asset("Xưởng A", code="XA")
    make_site("A", root, user)
    make_asset("Xưởng B", code="XB")
    client.force_login(user)
    head = "Tên,Loại,Loại vị trí,Tài sản cha\n"
    page = upload(client, "assets", head + "Bơm,Thiết bị,Thành phần của,XB\n")
    assert "không tìm thấy “XB”" in page.content.decode()
    good = head + "Bơm,Thiết bị,Tại vị trí,XA\nQuạt,Thiết bị,,Xưởng A\n"
    # Loại vị trí để trống thì dùng giá trị mặc định.
    assert confirm(client, "assets", good).status_code == 302
    pump = Asset.objects.get(name="Bơm")
    assert (pump.full_name, pump.placement) == ("Xưởng A / Bơm", "located_at")
    assert Asset.objects.get(name="Quạt").placement == "part_of"
    assert not Asset.objects.find_problems()[0]


@pytest.mark.fr("FR-013")
@pytest.mark.parametrize(
    ("days", "saved"),
    [("1095", 1095), ("1.000", None), ("1,000", None), ("0", None), ("36501", None)],
)
def test_import_service_life_refuses_ambiguous_numbers(
    client: Client, roles: None, days: str, saved: int | None
) -> None:
    user = grant_role(UserFactory.create(), "asset_staff")
    make_site("Site A", make_asset("Xưởng", code="XA"), user)
    client.force_login(user)
    text = (
        "Tên;Loại;Loại vị trí;Tài sản cha;Ngày bắt đầu sử dụng;Thời gian sử dụng (ngày)\n"
        f"Bơm;Thiết bị;Thành phần của;XA;23-06-2021;{days}\n"
    )
    confirm(client, "assets", text)
    pump = Asset.objects.filter(name="Bơm").first()
    assert (pump and pump.service_life_days) == saved


def test_failed_save_reports_row_and_rolls_back(client: Client, roles: None) -> None:
    """Người theo Site không tạo được tài sản gốc; lỗi này chỉ biết lúc ghi."""
    user = grant_role(UserFactory.create(), "asset_staff")
    make_site("A", make_asset("Xưởng A", code="XA"), user)
    client.force_login(user)
    text = "Tên,Loại,Tài sản cha\nBơm,Thiết bị,XA\nGốc mới,Thiết bị,\n"
    token = upload(client, "assets", text).context["token"]
    # Lần ghi hỏng không được dùng mất mã: gửi lại vẫn báo đúng lỗi của dòng.
    for _ in range(2):
        page = confirm(client, "assets", text, token)
        assert "Chọn tài sản cha trong Site của bạn" in page.content.decode()
    assert not Asset.objects.filter(name="Bơm").exists()


def test_import_work_orders_as_drafts(client: Client, roles: None) -> None:
    user = grant_role(UserFactory.create(), "maintenance_staff")
    make_site("A", make_asset("Xưởng A", code="XA"), user)
    client.force_login(user)
    head = "Tên,Tài sản,Ngày bắt đầu dự kiến,Ngày kết thúc dự kiến\n"
    assert confirm(client, "work-orders", head + "Bơm mỡ,XA,31-12-2026 08:30,01/01/2027\n")
    order = WorkOrder.objects.get()
    assert (order.status.code, order.created_by) == (Status.DRAFT, user)
    assert order.planned_start is not None
    assert order.planned_start.isoformat() == "2026-12-31T01:30:00+00:00"
    page = upload(client, "work-orders", head + "Bơm mỡ,XA,02-01-2027,01-01-2027\n")
    assert "phải sau ngày bắt đầu" in page.content.decode()
    assert (
        "Không có cột: Trạng thái"
        in upload(client, "work-orders", "Tên,Tài sản,Trạng thái\nA,XA,Mở\n").content.decode()
    )


def test_import_needs_add_permission(client: Client, roles: None) -> None:
    client.force_login(grant_role(UserFactory.create(), "guest"))
    for key in ("parts", "assets", "work-orders"):
        assert client.get(f"/import/{key}/").status_code == 403
        assert client.post(f"/import/{key}/", {"content": "Tên\nA\n"}).status_code == 403
    assert client.get("/import/work-order-statuses/").status_code == 404


def test_every_editable_catalog_has_a_working_template(signed_in: Client) -> None:
    keys = [definition.slug for definition in all_definitions() if definition.fields]
    assert len(keys) > 15
    for key in keys:
        spec = find_import(key)
        assert spec is not None
        if signed_in.get(f"/import/{key}/").status_code == 403:
            continue  # danh mục quản trị không được thêm
        template = signed_in.get(f"/import/{key}/?template=1").content.decode("utf-8-sig")
        assert template.strip().split(",") == list(spec.columns().values()), key


def test_duplicates_inside_one_file_are_reported(signed_in: Client) -> None:
    """Xem trước chưa thấy trùng vì chưa dòng nào nằm trong DB."""
    UserFactory.create(username="tho1")
    text = "Tên,Tài khoản đăng nhập\nAn,tho1\nBình,tho1\n"
    page = confirm(signed_in, "employees", text)
    assert page.status_code == 200
    first, second = page.context["table"].rows
    assert first.errors == []
    assert second.errors
    assert not Employee.objects.filter(name__in=["An", "Bình"]).exists()


def test_one_preview_is_saved_only_once(signed_in: Client) -> None:
    text = "Tên\nDầu 46\n"
    token = upload(signed_in, "parts", text).context["token"]
    assert confirm(signed_in, "parts", text, token).status_code == 302
    again = confirm(signed_in, "parts", text, token)
    assert "đã được nhập hoặc đã hết hạn" in again.content.decode()
    assert "không nhập thêm" in confirm(signed_in, "parts", text, "bia").content.decode()
    assert Part.objects.count() == 1


def test_preview_token_is_personal_and_expires(
    signed_in: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = "Tên\nDầu 46\n"
    token = upload(signed_in, "parts", text).context["token"]
    other = Client()
    other.force_login(UserFactory.create(is_superuser=True))
    assert "không nhập thêm" in confirm(other, "parts", text, token).content.decode()
    with monkeypatch.context() as patch:
        patch.setattr(receipts, "MAX_AGE", timedelta(seconds=-1))
        assert "không nhập thêm" in confirm(signed_in, "parts", text, token).content.decode()
    assert not Part.objects.exists()
    assert confirm(signed_in, "parts", text, token).status_code == 302


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_double_click_saves_once(client: Client) -> None:
    """Hai yêu cầu xác nhận chạy cùng lúc trên hai kết nối."""
    user = UserFactory.create(is_superuser=True)
    client.force_login(user)
    text = "Tên\n" + "".join(f"Dầu {number}\n" for number in range(40))
    token = upload(client, "parts", text).context["token"]
    ready = Barrier(2)

    def send(_: int) -> int:
        other = Client()
        other.cookies = client.cookies
        try:
            ready.wait(timeout=10)
            return int(confirm(other, "parts", text, token).status_code)
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(send, range(2))) == [200, 302]
    assert Part.objects.count() == 40
