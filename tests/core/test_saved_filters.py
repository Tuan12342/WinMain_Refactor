from __future__ import annotations

import pytest
from django.http import QueryDict
from django.test import Client

from apps.accounts.models import User
from apps.core.models import SavedFilter
from tests.factories import UserFactory, grant_role

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-070")]
LIST_URL = "/lists/work-orders/"
SAVE_URL = f"{LIST_URL}filters/"


@pytest.fixture
def viewer(client: Client, roles: None) -> User:
    user = grant_role(UserFactory.create(), "guest")
    client.force_login(user)
    return user


def save(client: Client, name: str, params: str, **extra: str) -> None:
    assert client.post(SAVE_URL, {"name": name, "params": params, **extra}).status_code == 302


def query_of(location: str) -> dict[str, list[str]]:
    return dict(QueryDict(location.partition("?")[2]).lists())


def test_save_open_and_delete(client: Client, viewer: User) -> None:
    params = "view=kanban&q=b%C6%A1m&preset=overdue&preset=mine&group=status,assignee"
    save(client, "Bơm trễ", params)
    saved = SavedFilter.objects.get()
    opened = client.get(f"/filters/{saved.pk}/")
    assert query_of(opened["Location"]) == dict(QueryDict(params).lists())
    assert client.get(opened["Location"]).status_code == 200
    assert "Bơm trễ" in client.get(LIST_URL).content.decode()
    # Mở trang xoá chỉ hỏi lại, chưa xoá.
    assert client.get(f"/filters/{saved.pk}/delete/").status_code == 200
    assert SavedFilter.objects.exists()
    client.post(f"/filters/{saved.pk}/delete/")
    assert not SavedFilter.objects.exists()


def test_default_opens_only_on_bare_url(client: Client, viewer: User) -> None:
    save(client, "A", "preset=overdue", is_default="1")
    save(client, "B", "preset=finished", is_default="1")
    assert list(SavedFilter.objects.filter(is_default=True).values_list("name", flat=True)) == ["B"]
    response = client.get(LIST_URL)
    assert query_of(response["Location"]) == {"view": ["list"], "preset": ["finished"]}
    assert client.get(f"{LIST_URL}?view=list").status_code == 200


def test_same_name_overwrites(client: Client, viewer: User) -> None:
    save(client, "A", "preset=overdue")
    save(client, "A", "preset=mine")
    assert SavedFilter.objects.get().params["preset"] == ["mine"]


def test_params_are_checked_on_save_and_on_open(client: Client, viewer: User) -> None:
    save(client, "A", "preset=hack&password=1&sort=user__password")
    saved = SavedFilter.objects.get()
    assert saved.params == {"view": ["list"]}
    saved.params = {"password": ["1"], "status": ["abc"], "group": ["password"], "view": ["list"]}
    saved.save()
    opened = client.get(f"/filters/{saved.pk}/")
    # Giá trị hỏng đi theo để trang danh sách báo; tham số lạ thì không.
    assert query_of(opened["Location"]) == {"view": ["list"], "status": ["abc"]}
    page = client.get(opened["Location"])
    assert "đã bỏ qua: Trạng thái" in page.content.decode()


def test_filters_are_private(client: Client, viewer: User) -> None:
    foreign = SavedFilter.objects.create(
        user=UserFactory.create(), list_key="work-orders", name="Riêng"
    )
    assert "Riêng" not in client.get(f"{LIST_URL}?view=list").content.decode()
    for path in ("", "delete/"):
        assert client.get(f"/filters/{foreign.pk}/{path}").status_code == 404
    assert client.post(f"/filters/{foreign.pk}/delete/").status_code == 404
    assert SavedFilter.objects.filter(pk=foreign.pk).exists()


def test_name_is_required(client: Client, viewer: User) -> None:
    save(client, "  ", "preset=mine")
    assert not SavedFilter.objects.exists()
    assert "Chưa lưu được bộ lọc" in client.get(f"{LIST_URL}?view=list").content.decode()
