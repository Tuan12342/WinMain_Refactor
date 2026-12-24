from __future__ import annotations

from smtplib import SMTPException
from typing import Any

import pytest
from django.core import mail
from django.core.mail import EmailMessage
from django.test import Client

from apps.accounts.models import Employee, User
from apps.core.models import GeneralSetting
from apps.workorders.models import WorkOrder
from apps.workorders.notifications import recipients
from apps.workorders.statuses import Status
from apps.workorders.transitions import apply
from tests.factories import make_work_order

from .conftest import Plant

pytestmark = [pytest.mark.django_db, pytest.mark.fr("FR-072")]
OFF = "Gửi email đang tắt trong Cấu hình chung."


@pytest.fixture
def order(client: Client, plant: Plant) -> WorkOrder:
    client.force_login(plant.manager)
    worker = Employee.objects.create(name="Thợ", work_email="tho@example.com")
    found = make_work_order(
        plant.machine, "Thay\ndầu", Status.CHECKED, assignee=worker, approver=plant.manager
    )
    found.email_recipients.add(worker)
    return found


def turn_on() -> None:
    GeneralSetting.objects.create(pk=GeneralSetting.ONLY_ID, send_mail=True)


def send_form(client: Client, order: WorkOrder, action: str, **changes: Any) -> Any:
    order.refresh_from_db()
    worker = str(order.assignee_id)
    data: dict[str, Any] = {
        "action": action,
        "version": order.updated_at.isoformat(),
        "assignee": worker,
    }
    data |= {"shown": "assignee,email_recipients", "email_recipients": [worker]}
    return client.post(f"/work-orders/{order.pk}/", data | changes, follow=True)


def test_email_disabled_by_default(
    client: Client, order: WorkOrder, django_capture_on_commit_callbacks: Any
) -> None:
    assert OFF in client.get(f"/work-orders/{order.pk}/").content.decode()
    with django_capture_on_commit_callbacks(execute=True):
        send_form(client, order, "open")
        response = send_form(client, order, "notify")
    assert OFF in response.content.decode()
    assert mail.outbox == []


def test_email_sent_once_per_person_after_commit(
    client: Client, order: WorkOrder, plant: Plant, django_capture_on_commit_callbacks: Any
) -> None:
    turn_on()
    with django_capture_on_commit_callbacks(execute=True):
        apply(order, "open", by=plant.manager)
        assert mail.outbox == []
    (message,) = mail.outbox
    assert message.to == ["tho@example.com"]
    assert order.code in message.subject
    assert "\n" not in message.subject


def test_button_saves_new_recipients_before_sending(client: Client, order: WorkOrder) -> None:
    turn_on()
    extra = Employee.objects.create(name="Kho", work_email="kho@example.com")
    page = send_form(client, order, "notify", email_recipients=[str(extra.pk)])
    assert "Đã gửi email cho 2 người" in page.content.decode()
    assert set(mail.outbox[0].to) == {"kho@example.com", "tho@example.com"}


def test_people_who_left_get_no_email(order: WorkOrder, plant: Plant) -> None:
    User.objects.filter(pk=plant.manager.pk).update(email="quanly@example.com")

    def addresses() -> set[str]:
        return set(recipients(WorkOrder.objects.get(pk=order.pk)))

    assert addresses() == {"tho@example.com", "quanly@example.com"}
    plant.site_a.users.remove(plant.manager)
    Employee.objects.filter(name="Thợ").update(active=False)
    assert addresses() == set()


def test_smtp_failure_keeps_transition(
    client: Client,
    order: WorkOrder,
    monkeypatch: pytest.MonkeyPatch,
    django_capture_on_commit_callbacks: Any,
) -> None:
    turn_on()

    def fail(self: EmailMessage, fail_silently: bool = False) -> int:
        raise SMTPException("từ chối")

    monkeypatch.setattr(EmailMessage, "send", fail)
    with django_capture_on_commit_callbacks(execute=True):
        assert send_form(client, order, "open").status_code == 200
    order.refresh_from_db()
    assert order.status.code == Status.OPEN
    response = send_form(client, order, "notify")
    assert "Máy chủ email không nhận thư" in response.content.decode()
