from __future__ import annotations

import re
from io import BytesIO, StringIO

import pytest
from django.core.management import call_command
from PIL import Image
from playwright.sync_api import Page, expect

from apps.assets.models import Asset, LocationHistory
from apps.catalogs.models import Bom, BomLine, EventType, Part
from tests.factories import (
    PASSWORD,
    UserFactory,
    grant_role,
    make_asset,
    make_site,
    make_work_order,
)

from .conftest import assert_page_ok, choose, network_down
from .test_login_flow import log_in

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True, serialized_rollback=True),
]


@pytest.fixture
def machine(page: Page) -> Asset:
    """Đã đăng nhập bằng người quản lý tài sản của Site Xi măng."""
    call_command("sync_roles", stdout=StringIO())
    user = grant_role(UserFactory.create(username="taisan"), "asset_manager", "maintenance_manager")
    root = make_asset("Xưởng Xi măng")
    make_asset("Dây chuyền 2", root)
    found = make_asset("Máy nghiền", make_asset("Dây chuyền 1", root), code="MN-01")
    make_asset("Vòng bi đỡ", found)
    make_site("Xi măng", root, user)
    make_work_order(found, "Thay dầu hộp số")
    bom = Bom.objects.create(name="Máy nghiền bi")
    BomLine.objects.create(bom=bom, part=Part.objects.create(name="Phớt chặn"), quantity=2)
    EventType.objects.create(name="Va đập")
    page.goto("/")
    log_in(page, "taisan", PASSWORD)
    expect(page.get_by_role("heading", name="Bảng làm việc")).to_be_visible()
    return found


def open_tab(page: Page, name: str) -> None:
    page.get_by_role("tab", name=name).click()


def photo() -> bytes:
    output = BytesIO()
    Image.new("RGB", (900, 600), "#7a8894").save(output, "JPEG")
    return output.getvalue()


def test_tree_by_keyboard_and_search(page: Page, machine: Asset) -> None:
    page.goto("/assets/tree/")
    root = page.get_by_label("Tài sản bên trong Xưởng Xi măng")
    root.focus()
    page.keyboard.press("Enter")
    page.get_by_label("Tài sản bên trong Dây chuyền 1").click()
    link = page.get_by_role("link", name="Máy nghiền")
    expect(link).to_be_visible()
    assert_page_ok(page, "asset-tree")

    page.get_by_label("Tìm tài sản").fill("khong co")
    page.keyboard.press("Enter")
    expect(page.get_by_role("heading", name=re.compile("Không có tài sản nào"))).to_be_visible()
    assert_page_ok(page, "asset-tree-empty")
    page.get_by_label("Tìm tài sản").fill("may nghien")
    page.keyboard.press("Enter")
    expect(page.get_by_text("Xưởng Xi măng / Dây chuyền 1")).to_be_visible()
    assert_page_ok(page, "asset-tree-found")
    page.get_by_role("link", name="Máy nghiền").click()
    expect(page).to_have_url(re.compile(rf"/assets/{machine.pk}/"))


def test_tree_branch_retries_after_lost_network(page: Page, machine: Asset) -> None:
    page.goto("/assets/tree/")
    with network_down(page, "**/assets/tree/*/"):
        page.get_by_label("Tài sản bên trong Xưởng Xi măng").click()
        expect(page.get_by_text("Không tải được")).to_be_visible()
    page.get_by_role("button", name="Thử lại").click()
    expect(page.get_by_role("link", name="Dây chuyền 1")).to_be_visible()


def test_asset_lists(page: Page, machine: Asset) -> None:
    for key in ("assets", "asset-parts", "asset-moves"):
        page.goto(f"/lists/{key}/?view=list")
        assert_page_ok(page, f"list-{key}")


def test_edit_tabs_images_and_parts(page: Page, machine: Asset) -> None:
    page.goto(f"/assets/{machine.pk}/")
    # Hàng tab nằm dưới màn hình đầu; đưa tab vào chỗ nhìn thấy không được cuộn cả trang.
    assert page.evaluate("scrollY") == 0
    assert_page_ok(page, "asset-detail")

    with page.expect_response(lambda reply: "/images/1/" in reply.url):
        page.locator("#gallery input[type=file]").first.set_input_files(
            {"name": "may.jpg", "mimeType": "image/jpeg", "buffer": photo()}
        )
    expect(page.get_by_alt_text("Ảnh 1 của Máy nghiền")).to_be_visible()

    open_tab(page, "Vật tư")
    expect(page.get_by_role("button", name="Cập nhật vật tư từ BOM")).to_be_visible()
    choose(page, "boms", "nghien", "Máy nghiền bi", prefix="bom_")
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Cập nhật vật tư từ BOM").click()
    expect(page.get_by_text("Đã thêm 1 vật tư.")).to_be_visible()
    page.get_by_role("button", name="Sửa Phớt chặn").click()
    page.get_by_label("SL", exact=True).fill("5")
    page.get_by_role("button", name="Lưu vật tư").click()
    expect(page.locator("#lines-parts td[data-label=SL]")).to_have_text("5")
    expect(page.locator("#lines-parts")).to_have_count(1)
    expect(page.get_by_role("button", name="Cập nhật vật tư từ BOM")).to_have_count(1)
    expect(page.locator("#parts_add")).to_be_focused()
    assert_page_ok(page, "asset-parts")

    for tab, shown in (
        ("Thông số/Sự kiện", "Chưa có thông số nào"),
        ("Nhân viên", "Chưa có người dùng nào"),
        ("Tài liệu", "Chưa có tài liệu nào"),
        ("Lịch sử", "Thay dầu hộp số"),
    ):
        open_tab(page, tab)
        expect(page.get_by_text(shown).first).to_be_visible()
    assert_page_ok(page, "asset-history")

    open_tab(page, "Bảo hành")
    page.locator("#id_warranty_start").fill("2026-02-01")
    page.locator("#id_warranty_end").fill("2026-01-01")
    page.get_by_role("button", name="Lưu", exact=True).click()
    expect(page.get_by_role("alert").first).to_be_visible()
    expect(page.locator("#id_warranty_end")).to_be_visible()
    assert_page_ok(page, "asset-errors")
    page.locator("#id_warranty_end").fill("2027-02-01")
    page.get_by_role("button", name="Lưu", exact=True).click()
    expect(page.get_by_text("Đã lưu tài sản.")).to_be_visible()


def test_relocate_dialog(page: Page, machine: Asset) -> None:
    page.goto(f"/assets/{machine.pk}/")
    opener = page.get_by_role("button", name="Đổi vị trí")
    opener.click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_text("2 tài sản")).to_be_visible()
    assert_page_ok(page, "asset-relocate")
    dialog.get_by_role("button", name="Huỷ").click()
    expect(dialog).to_be_hidden()
    expect(opener).to_be_focused()

    opener.click()
    dialog.get_by_role("button", name="Đổi vị trí").click()
    expect(dialog.locator(".form-error, .invalid-feedback").first).to_be_visible()
    assert_page_ok(page, "asset-relocate-errors")
    expect(dialog.locator("#move_target-ts-control")).to_be_focused()
    choose(page, "target", "chuyen 2", "Dây chuyền 2", prefix="move_")
    dialog.get_by_role("button", name="Đổi vị trí").click()
    expect(page.get_by_text("Đã đổi vị trí 2 tài sản.")).to_be_visible()
    expect(page.get_by_role("heading", name="Thay đổi vị trí (1)")).to_be_visible()
    assert LocationHistory.objects.get().asset_count == 2


def test_create_child(page: Page, machine: Asset) -> None:
    page.goto(f"/assets/{machine.pk}/")
    page.get_by_role("link", name="Thêm tài sản con").click()
    assert_page_ok(page, "asset-create")
    page.locator("#id_name").fill("Hộp số")
    page.locator("#id_category").select_option(label="Thiết bị")
    page.get_by_role("button", name="Tạo tài sản").click()
    expect(page.get_by_text("Đã tạo tài sản “Hộp số”.")).to_be_visible()
    assert Asset.objects.get(name="Hộp số").full_name.endswith("Máy nghiền / Hộp số")


def test_relocate_warns_about_unsaved_fields(page: Page, machine: Asset) -> None:
    page.goto(f"/assets/{machine.pk}/")
    page.locator("#id_code").fill("MN-02")
    page.locator("#id_code").blur()
    page.get_by_role("button", name="Đổi vị trí").click()
    question = page.locator("#confirm-dialog")
    expect(question.get_by_text("chưa lưu và sẽ mất")).to_be_visible()
    question.get_by_role("button", name="Vẫn đổi vị trí").click()
    expect(page.locator("#move-dialog").get_by_text("2 tài sản")).to_be_visible()
