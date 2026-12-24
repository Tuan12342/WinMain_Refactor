"""Nội dung phiếu sinh ra: của luật, để trống thì của kế hoạch."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from apps.accounts.models import Employee
from apps.assets.models import Project
from apps.catalogs import models as catalogs
from apps.core.models import Attachment
from apps.planning.builder import COPIED
from apps.planning.generation import run_time_rules
from apps.planning.models import MaintenancePlan, PlanPart, RulePart, TimeRule
from apps.workorders.models import WorkOrder
from apps.workorders.removal import delete_work_order

from .conftest import Mill, at, make_plan, time_rule

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-045")]


def values(mill: Mill, tag: str) -> dict[str, Any]:
    return {
        "assignee": Employee.objects.create(name=f"Thợ {tag}"),
        "approver": mill.boss if tag == "kế hoạch" else mill.reader,
        "work_order_type": catalogs.WorkOrderType.objects.create(name=f"Loại {tag}"),
        "priority": catalogs.Priority.objects.create(name=f"Mức {tag}", value=len(tag)),
        "error_type": catalogs.ErrorType.objects.create(name=f"Lỗi {tag}"),
        "project": Project.objects.create(name=f"Dự án {tag}", site=mill.site),
        "overview": f"Tổng quan {tag}",
        "description": f"Hướng dẫn {tag}",
        "completion_days": 2 if tag == "kế hoạch" else 0,
    }


def generate(rule: TimeRule) -> WorkOrder:
    return run_time_rules(at(1)).created[0]


@pytest.mark.parametrize("name", [*COPIED, "project", "completion_days"])
def test_blank_override_inherits_plan(mill: Mill, name: str) -> None:
    ours, own = values(mill, "kế hoạch"), values(mill, "luật")
    plan = make_plan(mill, **ours)
    blank = generate(time_rule(plan, at(1), name="Trống"))
    filled = generate(time_rule(plan, at(1), name="Riêng", **{name: own[name]}))

    def shown(order: WorkOrder) -> Any:
        if name != "completion_days":
            return getattr(order, name)
        assert order.planned_start is not None
        assert order.planned_end is not None
        return (order.planned_end - order.planned_start) // timedelta(days=1)

    assert (shown(blank), shown(filled)) == (ours[name], own[name])


def names(order: WorkOrder) -> tuple[list[str], list[str]]:
    return (
        sorted(line.task.name for line in order.tasks.select_related("task")),
        sorted(str(line.part.name) for line in order.parts.select_related("part")),
    )


def test_tasks_and_parts_come_from_rule_or_plan(mill: Mill) -> None:
    oil, bolt, clean = (
        catalogs.Task.objects.create(name=name, estimate_hours=1) for name in ("Dầu", "Ốc", "Lau")
    )
    group = catalogs.TaskGroup.objects.create(name="Nhóm")
    group.tasks.add(oil, bolt)
    grease, belt = (catalogs.Part.objects.create(name=name) for name in ("Mỡ", "Đai"))
    plan = make_plan(mill)
    plan.tasks.add(oil)
    plan.task_groups.add(group)
    PlanPart.objects.create(plan=plan, part=grease, quantity=3, price=5)
    first = generate(time_rule(plan, at(1), name="Trống"))
    assert names(first) == (["Dầu", "Ốc"], ["Mỡ"])
    line = first.parts.get()
    assert (line.quantity, line.price, line.usage) == (3, 5, "is_planning")
    assert list(first.task_groups.all()) == [group]

    rule = time_rule(plan, at(1), name="Riêng")
    rule.tasks.add(clean)
    RulePart.objects.create(time_rule=rule, part=belt, quantity=1)
    # Luật chỉ thay phần nó có; nhóm công việc vẫn của kế hoạch.
    assert names(generate(rule)) == (["Dầu", "Lau", "Ốc"], ["Đai"])


def test_people_and_assets_are_copied(mill: Mill) -> None:
    plan = make_plan(mill)
    person = Employee.objects.create(name="Người nhận")
    plan.email_recipients.add(person)
    plan.related_assets.add(mill.machine)
    order = generate(time_rule(plan, at(1)))
    assert list(order.email_recipients.all()) == [person]
    assert list(order.related_assets.all()) == [mill.machine]
    assert (order.plan, order.created_by) == (plan, None)


def test_project_of_another_site_is_dropped_with_a_note(mill: Mill) -> None:
    plan = make_plan(mill, project=Project.objects.create(name="Dự án", site=mill.site))
    rule = time_rule(plan, at(1), asset=mill.foreign)
    order = generate(rule)
    assert (order.asset, order.project) == (mill.foreign, None)
    assert "Bỏ dự án" in plan.logs.get().reason


def attach(plan: MaintenancePlan, mill: Mill) -> str:
    name = default_storage.save("attachments/huong-dan.pdf", ContentFile(b"%PDF"))
    Attachment.objects.create(
        target=plan, file=name, name="Hướng dẫn.pdf", size=4, uploaded_by=mill.boss
    )
    return name


def test_documents_share_the_file_until_the_last_owner_goes(
    mill: Mill,
    settings: Any,
    tmp_path: Path,
    django_capture_on_commit_callbacks: Any,
) -> None:
    settings.MEDIA_ROOT = tmp_path
    plan = make_plan(mill)
    name = attach(plan, mill)
    first = generate(time_rule(plan, at(1), name="A"))
    second = generate(time_rule(plan, at(1), name="B"))
    copied = Attachment.objects.for_object(first).get()
    assert (copied.name, copied.file.name) == ("Hướng dẫn.pdf", name)
    with django_capture_on_commit_callbacks(execute=True):
        delete_work_order(first, by=mill.boss)
    assert default_storage.exists(name)
    Attachment.objects.for_object(plan).delete()
    with django_capture_on_commit_callbacks(execute=True):
        delete_work_order(second, by=mill.boss)
    assert not default_storage.exists(name)
