from __future__ import annotations

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.catalogs.models import Bom, Part, Uom
from tests.factories import UserFactory, grant_role, make_asset

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-015")]


def test_new_bom_opens_its_lines(client: Client, admin: User) -> None:
    client.force_login(admin)
    created = client.post("/catalogs/boms/new/", {"name": "Bơm", "active": "on"})
    bom = Bom.objects.get()
    assert created["Location"] == f"/catalogs/boms/{bom.pk}/"
    page = client.get(created["Location"]).content.decode()
    assert "Vật tư của BOM" in page

    uom = Uom.objects.create(name="Cái")
    part = Part.objects.create(name="Phớt", price=70, uom=uom)
    url = f"/catalogs/boms/{bom.pk}/lines/lines/"
    form = client.post(url, {"part": part.pk, "fill": "1"}).context["panel"].form
    assert (form.initial["price"], form.initial["uom"]) == (70, uom)
    assert (
        "Phớt" in client.post(url, {"part": part.pk, "quantity": 2, "price": 70}).content.decode()
    )
    line = bom.lines.get()
    assert (line.quantity, line.created_by) == (2, admin)
    client.post(f"{url}{line.pk}/", {"action": "delete"})
    assert not bom.lines.exists()


def test_lines_need_edit_permission(client: Client, roles: None) -> None:
    bom = Bom.objects.create(name="Bơm")
    client.force_login(grant_role(UserFactory.create(), "asset_staff"))
    assert client.get(f"/catalogs/boms/{bom.pk}/lines/lines/").status_code == 403


def test_unknown_catalog_or_section(client: Client, admin: User) -> None:
    bom = Bom.objects.create(name="Bơm")
    client.force_login(admin)
    for url in (
        "/catalogs/khong-co/1/lines/lines/",
        f"/catalogs/boms/{bom.pk}/lines/khac/",
        f"/catalogs/uoms/{Uom.objects.create(name='Kg').pk}/lines/lines/",
    ):
        assert client.get(url).status_code == 404


def test_bom_in_use_cannot_be_deleted(client: Client, admin: User) -> None:
    bom = Bom.objects.create(name="Bơm")
    machine = make_asset("Máy")
    machine.boms.add(bom)
    client.force_login(admin)
    page = client.post(f"/catalogs/boms/{bom.pk}/delete/").content.decode()
    assert "đang gán cho tài sản" in page
    machine.boms.clear()
    client.post(f"/catalogs/boms/{bom.pk}/delete/")
    assert not Bom.objects.exists()
