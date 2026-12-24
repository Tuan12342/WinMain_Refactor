from __future__ import annotations

import zipfile
from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models import Model
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.assets.models import Asset
from apps.assets.services import rename_asset
from apps.core.chatter.services import record_changes, snapshot
from apps.core.models import Attachment, ChangeLog, Comment, Follower
from apps.workorders.models import WorkOrder
from tests.factories import UserFactory, grant_role, make_asset, make_work_order
from tests.scoping import TwoSites, make_two_sites

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-071")]


@pytest.fixture
def sites(roles: None) -> TwoSites:
    found = make_two_sites()
    grant_role(found.user_a, "maintenance_staff", "asset_staff")
    return found


def target_in(model: type[Model], sites: TwoSites, *, foreign: bool = False) -> Model:
    root = (sites.site_b if foreign else sites.site_a).root
    assert root is not None
    return make_work_order(root) if model is WorkOrder else make_asset("Máy", root)


def url_of(target: Model, action: str = "") -> str:
    return f"/chatter/{target._meta.model_name}/{target.pk}/{action}"


@pytest.mark.parametrize("model", [WorkOrder, Asset])
def test_comment_follow_changelog(client: Client, sites: TwoSites, model: type[Model]) -> None:
    target = target_in(model, sites)
    client.force_login(sites.user_a)
    body = "Đã thay <b>vòng bi</b>"
    page = client.post(url_of(target, "comment/"), {"body": body}).content.decode()
    assert "Đã thay &lt;b&gt;vòng bi&lt;/b&gt;" in page
    assert Comment.objects.for_object(target).get().author == sites.user_a

    for _ in range(2):  # bấm hai lần không tạo hai dòng
        page = client.post(url_of(target, "follow/"), {"follow": "1"}).content.decode()
    assert "Bỏ theo dõi" in page
    assert Follower.objects.for_object(target).count() == 1
    client.post(url_of(target, "follow/"), {"follow": "0"})
    assert not Follower.objects.for_object(target).exists()

    before = snapshot(target, ["name"])
    old = before["name"]
    target.name = "Tên mới"  # type: ignore[attr-defined]
    assert record_changes(target, before, snapshot(target, ["name"]), sites.user_a) == 1
    page = client.get(url_of(target)).content.decode()
    assert f"Tên: {old} → Tên mới" in page


def test_unchanged_fields_are_not_logged(sites: TwoSites) -> None:
    order = target_in(WorkOrder, sites)
    fields = ["name", "status", "planned_end", "related_assets", "generated_open"]
    before = snapshot(order, fields)
    assert record_changes(order, before, snapshot(order, fields), sites.user_a) == 0
    order.planned_end = timezone.now()  # type: ignore[attr-defined]
    order.related_assets.add(make_asset("Bơm"))  # type: ignore[attr-defined]
    assert record_changes(order, before, snapshot(order, fields), None) == 2
    logs = {log.field: log for log in ChangeLog.objects.for_object(order)}
    assert logs["related_assets"].new_value == "Bơm"
    assert logs["planned_end"].old_value == ""


def test_renaming_asset_is_logged(sites: TwoSites) -> None:
    machine = make_asset("Máy cũ", sites.site_a.root)
    rename_asset(machine, "Máy mới", by=sites.user_a)
    log = ChangeLog.objects.for_object(machine).get()
    assert (log.old_value, log.new_value, log.changed_by) == ("Máy cũ", "Máy mới", sites.user_a)


@pytest.mark.parametrize("model", [WorkOrder, Asset])
@pytest.mark.parametrize("action", ["", "comment/", "follow/", "attach/"])
def test_other_site_is_not_found(
    client: Client, sites: TwoSites, model: type[Model], action: str
) -> None:
    target = target_in(model, sites, foreign=True)
    client.force_login(sites.user_a)
    data = {"body": "x", "follow": "1"}
    url = url_of(target, action)
    response = client.post(url, data) if action else client.get(url)
    assert response.status_code == 404
    assert not Comment.objects.exists()
    assert not Follower.objects.exists()


def test_needs_permission_on_the_object(client: Client, sites: TwoSites) -> None:
    order = target_in(WorkOrder, sites)
    asset_only = grant_role(UserFactory.create(), "asset_staff")
    sites.site_a.users.add(asset_only)
    client.force_login(asset_only)
    assert client.get(url_of(order)).status_code == 403
    Comment.objects.create(target=order, author=sites.user_a, body="x")
    assert not Comment.objects.visible_to(asset_only).exists()
    assert client.get("/chatter/user/1/").status_code == 404


def test_empty_comment_shows_error(client: Client, sites: TwoSites) -> None:
    order = target_in(WorkOrder, sites)
    client.force_login(sites.user_a)
    page = client.post(url_of(order, "comment/"), {"body": "   "}).content.decode()
    assert "form-error" in page
    assert not Comment.objects.exists()


def test_long_history_is_cut_then_shown_in_full(client: Client, sites: TwoSites) -> None:
    order = target_in(WorkOrder, sites)
    for number in range(55):
        Comment.objects.create(target=order, author=sites.user_a, body=f"Dòng {number}")
    client.force_login(sites.user_a)
    page = client.get(url_of(order))
    assert len(page.context["entries"]) == 50
    assert "Xem thêm 5 mục cũ hơn" in page.content.decode()
    assert len(client.get(url_of(order) + "?all=1").context["entries"]) == 55


# File đính kèm


def office_file(*names: str) -> bytes:
    data = BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        for name in names:
            archive.writestr(name, "x")
    return data.getvalue()


def attach(client: Client, target: Model, name: str, data: bytes) -> str:
    upload = SimpleUploadedFile(name, data)
    return client.post(url_of(target, "attach/"), {"file": upload}).content.decode()


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("bản vẽ.pdf", b"%PDF-1.7 ..."),
        ("ẢNH.JPG", b"\xff\xd8\xff\xe0 ..."),
        ("bang.xlsx", office_file("[Content_Types].xml", "xl/workbook.xml")),
        ("ghi chu.txt", "Tiếng Việt".encode()),
    ],
)
def test_attachment_saved_and_downloaded(
    client: Client, sites: TwoSites, name: str, data: bytes
) -> None:
    order = target_in(WorkOrder, sites)
    client.force_login(sites.user_a)
    assert name in attach(client, order, name, data)
    saved = Attachment.objects.get()
    assert name not in str(saved.file.name)
    response = client.get(f"/attachments/{saved.pk}/")
    assert b"".join(response.streaming_content) == data  # type: ignore[attr-defined]
    assert response["Content-Disposition"].startswith("attachment")
    assert response["X-Content-Type-Options"] == "nosniff"


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("trang.html", b"<script>"),
        ("anh.svg", b"<svg/>"),
        ("chay.exe", b"MZ"),
        ("khong-duoi", b"%PDF-"),
        ("gia.pdf", b"MZ\x90"),
        ("gia.png", b"<script>"),
        ("gia.docx", office_file("xl/workbook.xml")),
        ("macro.docx", office_file("word/document.xml", "word/vbaProject.bin")),
        ("nhi-phan.txt", b"\0\1\2"),
    ],
)
def test_wrong_file_is_refused(client: Client, sites: TwoSites, name: str, data: bytes) -> None:
    order = target_in(WorkOrder, sites)
    client.force_login(sites.user_a)
    assert "form-error" in attach(client, order, name, data)
    assert not Attachment.objects.exists()


def test_too_large_file_is_refused(  # type: ignore[no-untyped-def]
    client: Client, sites: TwoSites, settings
) -> None:
    settings.ATTACHMENT_MAX_BYTES = 1024 * 1024
    client.force_login(sites.user_a)
    data = b"%PDF-" + b"x" * settings.ATTACHMENT_MAX_BYTES
    assert "File quá 1 MB" in attach(client, target_in(WorkOrder, sites), "to.pdf", data)
    assert not Attachment.objects.exists()


def test_panel_query_count_does_not_grow_with_files(  # type: ignore[no-untyped-def]
    client: Client, sites: TwoSites, django_assert_max_num_queries
) -> None:
    order = target_in(WorkOrder, sites)
    for number in range(12):
        Attachment.objects.create(
            target=order,
            file="x.pdf",
            name=f"{number}.pdf",
            size=1,
            uploaded_by=UserFactory.create(),
        )
    client.force_login(sites.user_a)
    client.get(url_of(order))
    with django_assert_max_num_queries(12):
        client.get(url_of(order))


def test_attachment_denied_other_site(client: Client, sites: TwoSites) -> None:
    order = target_in(WorkOrder, sites)
    client.force_login(sites.user_a)
    attach(client, order, "a.pdf", b"%PDF-1")
    url = f"/attachments/{Attachment.objects.get().pk}/"
    assert client.get(url).status_code == 200
    client.force_login(sites.user_b)
    assert client.get(url).status_code == 404


def test_attaching_needs_change_permission(client: Client, sites: TwoSites) -> None:
    order = target_in(WorkOrder, sites)
    viewer: User = sites.user_a
    viewer.groups.clear()
    client.force_login(viewer)
    assert "attach-form" not in client.get(url_of(order)).content.decode()
    upload = SimpleUploadedFile("a.pdf", b"%PDF-1")
    assert client.post(url_of(order, "attach/"), {"file": upload}).status_code == 403
