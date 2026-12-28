from __future__ import annotations

import pytest
from django.http import QueryDict
from django.test import Client
from django.utils import timezone

from apps.workorders.filters import WorkOrderFilterSet
from apps.workorders.presets import PRESETS
from apps.workorders.statuses import FINISHED, Status, start_of_today
from apps.workorders.tones import tone
from tests.factories import UserFactory, grant_role, make_work_order
from tests.scoping import make_two_sites

from .conftest import LIST_URL, Plant, definition, names, noon, results, state

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-070")]
LATE = {"Mở, trễ"}


def filter_query(plant: Plant, name: str) -> str:
    """Giá trị lọc để chỉ tìm ra phiếu đầu tiên và các phiếu cùng kiểu."""
    order, asset = plant.orders[0], plant.machine
    parent = type(asset).objects.get_parent(asset)
    values = {
        "code": order.code,
        "name": "mo, tre",
        "asset": asset.pk,
        "asset_name": "may nghien",
        "asset_code": "mn-01",
        "asset_path": "clinker / máy",
        "asset_parent": parent.pk,
        "asset_importance": asset.importance_id,
        "asset_location": asset.location_code_id,
        "asset_department": asset.managing_department_id,
        "asset_category": asset.category_id,
        "asset_partner": asset.partner_id,
        "created_by": plant.manager.pk,
    }
    value = values.get(name, getattr(order, f"{name}_id", None) if name not in values else None)
    assert value is not None, name
    return f"{name}={value}"


def test_all_25_legacy_search_fields_are_covered() -> None:
    dates = {"planned_end", "actual_start"}
    assert dates <= set(definition().date_fields)
    added = {"plan"}  # site cũ không có; dùng để mở phiếu của một kế hoạch
    assert len(set(WorkOrderFilterSet.base_filters) - added) + len(dates) == 25


@pytest.mark.parametrize("name", WorkOrderFilterSet.base_filters)
def test_each_filter_keeps_matching_rows(plant: Plant, name: str) -> None:
    current = state(plant.manager, filter_query(plant, name))
    assert current.ignored == []
    found = set(current.queryset().values_list("name", flat=True))
    assert found >= LATE
    assert found < names(plant.manager)
    assert len(current.chips()) == 1


def test_several_values_of_one_filter_are_alternatives(plant: Plant) -> None:
    draft, done = plant.orders[2], plant.orders[3]
    query = f"status={draft.status_id}&status={done.status_id}"
    assert names(plant.manager, query) == {"Trống ngày", "Đã đóng"}


def test_unknown_filter_ignored(plant: Plant) -> None:
    """Tên lạ và giá trị sai không làm hỏng trang, không mở rộng phạm vi."""
    query = "mat_khau=1&asset__site=2&sort=user__password&group=password,status&preset=hack&view=x"
    current = state(plant.manager, query)
    assert current.queryset().count() == 5
    assert current.params.dict() == {"view": "list", "group": "status"}


@pytest.mark.parametrize(
    ("query", "label"),
    [
        ("status=abc", "Trạng thái"),
        ("status=99999999999999999999999", "Trạng thái"),
        ("date_from=32-13-2026", "Từ ngày"),
        ("date_to=9999-12-31", "Đến ngày"),
    ],
)
def test_bad_value_is_reported(client: Client, plant: Plant, query: str, label: str) -> None:
    client.force_login(plant.manager)
    response = client.get(f"{LIST_URL}?{query}")
    assert response.status_code == 200
    assert response.context["state"].ignored == [label]
    assert f"đã bỏ qua: {label}" in response.content.decode()


@pytest.mark.parametrize("bad", ["date_from=0026-12-01", "status=abc"])
def test_bad_value_is_still_reported_after_redirect(client: Client, plant: Plant, bad: str) -> None:
    """Form luôn gửi kèm ô trống nên luôn bị chuyển trang; cảnh báo không được mất theo."""
    client.force_login(plant.manager)
    page = client.get(f"{LIST_URL}?view=list&q=&group=&{bad}", follow=True)
    assert len(page.redirect_chain) == 1
    assert "đã bỏ qua: " in page.content.decode()


def test_bad_date_keeps_the_chosen_date_field(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    query = "view=list&q=&date_field=actual_end&date_from=0026-12-01"
    page = client.get(f"{LIST_URL}?{query}", follow=True)
    assert page.context["state"].date_field == "actual_end"


def test_filter_cannot_name_foreign_asset(plant: Plant) -> None:
    current = state(plant.manager, f"asset={plant.foreign.pk}")
    assert current.ignored == ["Tài sản"]
    assert str(plant.foreign) not in str(current.filterset.form)


def test_people_filters_only_offer_people_on_visible_orders(client: Client, roles: None) -> None:
    sites = make_two_sites()
    assert sites.site_a.root is not None and sites.site_b.root is not None
    approver, creator, foreign, unused = (
        UserFactory.create(username=f"nguoi-{name}") for name in ("duyet", "tao", "la", "thua")
    )
    make_work_order(sites.site_a.root, approver=approver, by=creator)
    make_work_order(sites.site_b.root, approver=foreign, by=foreign)
    client.force_login(sites.user_a)
    items = client.get("/lookup/users/?q=nguoi").json()["items"]
    assert {item["value"] for item in items} == {str(approver.pk), str(creator.pk)}
    # Đoán mã trên URL cũng không hiện tên người ngoài phạm vi.
    for name in ("approver", "created_by"):
        for person in (foreign, unused):
            query = f"{name}={person.pk}"
            assert state(sites.user_a, query).ignored != []
            page = client.get(f"{LIST_URL}?{query}", follow=True).content.decode()
            assert person.username not in page


def test_date_range_includes_both_ends(plant: Plant) -> None:
    today = timezone.localdate().isoformat()
    query = f"date_field=planned_start&date_from={today}&date_to={today}"
    assert names(plant.manager, query) == {"Mở, hôm nay"}


def test_sort_puts_empty_last_both_ways(plant: Plant) -> None:
    for sort in ("planned_start", "-planned_start"):
        current = state(plant.manager, f"sort={sort}")
        assert list(current.ordered(current.queryset()))[-1].name == "Trống ngày"


@pytest.mark.parametrize("column", [c for c in definition().columns if c.sort])
def test_each_column_sorts(plant: Plant, column) -> None:  # type: ignore[no-untyped-def]
    current = state(plant.manager, f"sort={column.key}")
    assert current.sort == column.key
    assert len(list(current.ordered(current.queryset()))) == 5


@pytest.mark.parametrize(
    ("preset", "expected"),
    [
        ("mine", {"Mở, trễ", "Đã huỷ"}),
        ("unfinished", {"Mở, trễ", "Mở, hôm nay", "Trống ngày"}),
        ("finished", {"Đã đóng", "Đã huỷ"}),
        # KB-07: phiếu huỷ tiến độ 0, hạn đã qua từ lâu, không nằm trong Quá hạn.
        ("overdue", {"Mở, trễ"}),
        ("today", {"Mở, hôm nay"}),
        ("by_time", {"Mở, trễ"}),
        ("by_meter", {"Mở, hôm nay"}),
        ("by_event", {"Đã đóng"}),
    ],
)
def test_preset_definitions(plant: Plant, preset: str, expected: set[str]) -> None:
    assert names(plant.manager, f"preset={preset}") == expected


def test_overdue_boundary_is_midnight_today(plant: Plant) -> None:
    make_work_order(plant.machine, "Đúng nửa đêm", planned_end=start_of_today())
    make_work_order(plant.machine, "Trưa nay", planned_end=noon())
    assert names(plant.manager, "preset=overdue") == {"Mở, trễ", "Đúng nửa đêm"}


def test_period_presets_contain_today(plant: Plant) -> None:
    for preset in ("today", "week", "month", "year"):
        found = names(plant.manager, f"preset={preset}")
        assert "Mở, hôm nay" in found
        assert "Đã huỷ" not in found
    assert set(PRESETS) == {
        "mine",
        "unfinished",
        "finished",
        "overdue",
        "today",
        "week",
        "month",
        "year",
        "by_time",
        "by_meter",
        "by_event",
        "awaiting_me",
        "awaiting_all",
        "backlog",
    }


def test_shared_link_uses_scope_of_the_reader(client: Client, plant: Plant) -> None:
    other = grant_role(UserFactory.create(), "maintenance_staff")
    plant.site_b.users.add(other)
    link = state(plant.manager, "preset=unfinished&q=lò").url()
    client.force_login(other)
    page = client.get(link)
    assert [row.name for row in page.context["rows"]] == ["Của Site khác"]


@pytest.mark.parametrize(
    ("status", "generated", "due", "css"),
    [
        (Status.REQUESTED, False, -5, "tone-requested"),
        (Status.OPEN, True, 5, "tone-generated"),
        (Status.OPEN, True, -5, "tone-overdue-generated"),
        (Status.OPEN, False, -5, "tone-overdue"),
        (Status.OPEN, False, 5, None),
        (Status.IN_PROGRESS, True, 5, None),
        (Status.DONE, False, -5, None),
        (Status.CANCELLED, True, -5, None),
    ],
)
def test_row_tone(plant: Plant, status: int, generated: bool, due: int, css: str | None) -> None:
    order = make_work_order(
        plant.machine, status=status, generated_open=generated, planned_end=noon(due)
    )
    found = tone(order)
    assert (found.css if found else None) == css
    if found and found.css != "tone-requested":  # cột Trạng thái đã nói rõ
        assert found.label
    if css and "overdue" in css:
        assert found is not None
        assert found.label.startswith("Quá hạn")
        assert order in results(plant.manager, "preset=overdue")
    assert not (status in FINISHED and found)


def test_blank_params_redirect_to_short_url(client: Client, plant: Plant) -> None:
    client.force_login(plant.manager)
    response = client.get(f"{LIST_URL}?view=list&q=&status=&group=status&group=&group=assignee")
    assert response.status_code == 302
    query = QueryDict(response["Location"].partition("?")[2])
    assert query.dict() == {"view": "list", "group": "status,assignee"}
    assert client.get(response["Location"]).status_code == 200


def test_list_query_count_does_not_grow_with_rows(  # type: ignore[no-untyped-def]
    client: Client, plant: Plant, django_assert_max_num_queries
) -> None:
    for number in range(30):
        make_work_order(plant.machine, f"Loạt {number}", assignee=plant.employee)
    client.force_login(plant.manager)
    client.get(f"{LIST_URL}?view=list")
    with django_assert_max_num_queries(30):
        client.get(f"{LIST_URL}?view=list")
