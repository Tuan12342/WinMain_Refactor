from __future__ import annotations

from io import StringIO

import pytest
from django import forms
from django.apps import apps
from django.contrib.auth.models import AnonymousUser
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import ForeignKey, ManyToManyField, Model

from apps.accounts.models import User
from apps.assets.fields import (
    ScopedModelChoiceField,
    ScopedModelMultipleChoiceField,
    replace_visible,
)
from apps.assets.models import Asset, Project, Site
from apps.assets.scoping import site_root_paths, visible_assets
from apps.core.crud.definition import CatalogDefinition, all_definitions, register
from apps.workorders.models import WorkOrder
from apps.workorders.services import check_project
from tests.factories import UserFactory, make_asset, make_site
from tests.scoping import (
    GLOBAL_APPS,
    GLOBAL_MODELS,
    ISOLATED_MODELS,
    assert_form_rejects_foreign_ids,
    assert_model_isolated,
    make_two_sites,
)

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-001")]


def test_user_without_site_sees_nothing(user: User) -> None:
    make_asset("Xưởng A")
    assert not visible_assets(user).exists()


def test_site_without_root_adds_nothing(user: User) -> None:
    make_asset("Xưởng A")
    Site.objects.get(is_system=True).users.add(user)
    make_site("Chưa có gốc", None, user)
    assert not visible_assets(user).exists()


def test_two_sites_union(user: User) -> None:
    roots = [make_asset(f"Xưởng {letter}") for letter in "ABC"]
    children = [make_asset("Máy", root) for root in roots]
    make_site("A", roots[0], user)
    make_site("B", roots[1], user)
    assert set(visible_assets(user)) == {roots[0], children[0], roots[1], children[1]}


def test_site_rooted_inside_another_site_is_redundant(user: User) -> None:
    root = make_asset("Xưởng")
    line = make_asset("Dây chuyền", root)
    make_site("Cả xưởng", root, user)
    make_site("Một dây chuyền", line, user)
    assert site_root_paths(user) == [root.path]
    assert visible_assets(user).count() == 2


def test_prefix_sibling_not_leaked(user: User) -> None:
    """Đủ 40 anh em để đường dẫn dùng cả chữ số lẫn chữ cái: 0001, 0010, 000A, 0011..."""
    root = make_asset("Gốc")
    siblings = [make_asset(f"Máy {number}", root) for number in range(40)]
    make_site("Một máy", siblings[0], user)
    own_child = make_asset("Cụm", siblings[0])
    assert siblings[0].path == "00010001"
    assert siblings[36].path == "00010011"
    assert set(visible_assets(user)) == {siblings[0], own_child}


def test_ancestor_of_site_root_is_hidden(user: User) -> None:
    root = make_asset("Nhà máy")
    line = make_asset("Dây chuyền", root)
    make_site("Dây chuyền", line, user)
    assert list(visible_assets(user)) == [line]
    # Ngoại lệ đã chốt ở SC-003: tên cấp cha vẫn hiện trong đường dẫn.
    assert str(visible_assets(user).get()) == "Nhà máy / Dây chuyền"


def test_admin_sees_every_site(admin: User) -> None:
    make_asset("Xưởng A")
    make_asset("Xưởng B")
    assert visible_assets(admin).count() == 2


def test_inactive_and_anonymous_see_nothing(user: User) -> None:
    make_site("A", make_asset("Xưởng A"), user)
    user.is_active = False
    assert not visible_assets(user).exists()
    assert not Site.objects.visible_to(user).exists()
    assert not visible_assets(AnonymousUser()).exists()


def test_every_model_with_assets_is_registered() -> None:
    """Bảng mới trỏ tới Asset hoặc Site mà quên lọc thì test này đỏ."""
    linked: set[type[Model]] = {Asset}
    for model in apps.get_models():
        fields = (*model._meta.fields, *model._meta.many_to_many)
        if any(
            isinstance(field, ForeignKey | ManyToManyField) and field.related_model in {Asset, Site}
            for field in fields
        ):
            linked.add(model)
    assert linked <= set(ISOLATED_MODELS)


def test_every_model_is_classified() -> None:
    """Bảng nối gián tiếp (chỉ số, bình luận...) không bị test trên bắt, nên phải khai rõ."""
    unclassified = {
        model
        for config in apps.get_app_configs()
        if config.name.startswith("apps.") and config.label not in GLOBAL_APPS
        for model in config.get_models()
    }
    assert unclassified == set(ISOLATED_MODELS) | GLOBAL_MODELS


def test_catalog_screens_refuse_scoped_models() -> None:
    with pytest.raises(ValueError, match="phạm vi Site"):
        register(CatalogDefinition("projects", Project, "Thử", ("name",), ("name",)))


def test_replace_visible_keeps_hidden_links() -> None:
    sites = make_two_sites()
    account = UserFactory.create()
    account.sites.add(sites.site_a, sites.site_b)
    replace_visible(account.sites, [], sites.user_a)
    assert list(account.sites.all()) == [sites.site_b]


@pytest.mark.parametrize("model", ISOLATED_MODELS, ids=lambda model: model.__name__)
def test_model_is_isolated(model: type) -> None:
    assert_model_isolated(model, make_two_sites())


class ExampleForm(forms.Form):
    asset = ScopedModelChoiceField(Asset.objects.all(), required=False)
    related = ScopedModelMultipleChoiceField(Asset.objects.all(), required=False)
    site = ScopedModelChoiceField(Site.objects.all(), required=False)

    def scoped_to(self, user: User) -> ExampleForm:
        for field in self.fields.values():
            field.scope_to(user)  # type: ignore[attr-defined]
        return self


def test_form_rejects_foreign_ids() -> None:
    sites = make_two_sites()
    foreign = {Asset: make_asset("Máy B", sites.site_b.root), Site: sites.site_b}
    assert_form_rejects_foreign_ids(
        lambda data: ExampleForm(data).scoped_to(sites.user_a),
        foreign,  # type: ignore[arg-type]
    )
    own = str(sites.site_a.root_id)
    data = {"asset": own, "related": [own], "site": str(sites.site_a.pk)}
    assert ExampleForm(data).scoped_to(sites.user_a).is_valid()


def test_scoped_field_rejects_everything_until_scoped() -> None:
    sites = make_two_sites()
    assert "asset" in ExampleForm({"asset": str(sites.site_a.root_id)}).errors


def test_every_form_field_on_scoped_data_uses_scoped_field() -> None:
    """ModelForm tự sinh ô chọn tài sản không lọc; test này bắt trường hợp đó."""
    checked = 0
    pending: list[type] = [forms.BaseForm]
    while pending:
        form = pending.pop()
        pending += form.__subclasses__()
        if not form.__module__.startswith("apps."):
            continue
        for name, field in getattr(form, "base_fields", {}).items():
            queryset = getattr(field, "queryset", None)
            if queryset is not None and hasattr(queryset, "visible_to"):
                assert hasattr(field, "scope_to"), f"{form.__name__}.{name}"
                checked += 1
    assert checked


def test_site_filter_uses_index_on_demo_data(settings) -> None:  # type: ignore[no-untyped-def]
    from django.db import connection

    settings.DEBUG = True
    call_command("seed_demo", stdout=StringIO())
    assert Asset.objects.count() == 3600
    assert max(Asset.objects.values_list("depth", flat=True)) == 9
    assert User.objects.filter(is_active=True, username__startswith="mau.").count() == 30
    assert not any(Asset.objects.find_problems())

    viewer = UserFactory.create()
    line = Asset.objects.filter(depth=3).first()
    assert line is not None
    make_site("Khu vực", line, viewer)
    with connection.cursor() as cursor:
        cursor.execute("ANALYZE assets_asset")
    # Chỉ mục tiền tố phải nằm trong điều kiện tìm, không phải quét hết chỉ mục rồi mới lọc.
    plan = visible_assets(viewer).explain()
    assert "Index Cond" in plan, plan
    assert "Seq Scan" not in plan, plan

    # Dùng chung dữ liệu ở trên vì tạo lại mất nhiều giây.
    counts = (Asset.objects.count(), User.objects.count(), WorkOrder.objects.count())
    assert counts[2] == 5000
    orders = WorkOrder.objects.exclude(project=None).select_related("asset", "project__site__root")
    assert len(orders) > 3000
    for order in orders:
        check_project(order.project, order.asset)
    with pytest.raises(CommandError):
        call_command("seed_demo", stdout=StringIO())
    assert (Asset.objects.count(), User.objects.count(), WorkOrder.objects.count()) == counts


def test_generated_catalog_forms_use_scoped_fields() -> None:
    """Form sinh bằng modelform_factory không nằm trong module `apps.` nên test trên bỏ qua."""
    for definition in all_definitions():
        if not definition.fields:
            continue
        for name, field in definition.build_form().base_fields.items():
            queryset = getattr(field, "queryset", None)
            if queryset is not None and hasattr(queryset, "visible_to"):
                assert hasattr(field, "scope_to"), f"{definition.slug}.{name}"


def test_seed_demo_refuses_without_debug(settings) -> None:  # type: ignore[no-untyped-def]
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("seed_demo", stdout=StringIO())
    assert not Asset.objects.exists()
    assert not User.objects.exists()
