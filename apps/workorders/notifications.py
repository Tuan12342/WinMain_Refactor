"""Email thông báo của phiếu (FR-072). Tắt trong Cấu hình chung thì không gửi gì."""

from __future__ import annotations

import logging
from smtplib import SMTPException
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone

from apps.assets.scoping import visible_assets
from apps.core.models import GeneralSetting

if TYPE_CHECKING:
    from collections.abc import Iterable

    from apps.accounts.models import Employee
    from apps.assets.models import Asset

    from .models import WorkOrder

logger = logging.getLogger(__name__)


class MailProblem(Exception):
    """Không gửi được; thông báo hiện thẳng cho người dùng."""


def mail_problem() -> str:
    """Lý do hiện chưa gửi email được; rỗng là gửi được."""
    if not GeneralSetting.current().send_mail:
        return "Gửi email đang tắt trong Cấu hình chung."
    if settings.EMAIL_BACKEND.endswith("smtp.EmailBackend") and not settings.EMAIL_HOST:
        return "Máy chủ web chưa khai báo máy chủ gửi email (EMAIL_HOST)."
    return ""


def recipients(order: WorkOrder) -> list[str]:
    """Người nhận đã chọn, người giải quyết và người nghiệm thu; bỏ trùng, bỏ người thiếu email,
    người đã nghỉ và người không còn thấy phiếu."""
    addresses = work_emails([*order.email_recipients.all(), order.assignee], order.asset)
    # Tài khoản bị khoá thì không thấy tài sản nào.
    if order.approver and visible_assets(order.approver).filter(pk=order.asset.pk).exists():
        addresses.append(order.approver.email)
    return list(dict.fromkeys(address for address in addresses if address))


def work_emails(people: Iterable[Employee | None], asset: Asset) -> list[str]:
    """Email của người đang làm. Ai có tài khoản thì tài khoản đó phải thấy tài sản: thư nêu đường
    dẫn tài sản, có thể đã sang Site khác."""
    return [
        person.work_email
        for person in people
        if person
        and person.active
        and person.work_email
        and (person.user is None or visible_assets(person.user).filter(pk=asset.pk).exists())
    ]


def notify_work_order(order: WorkOrder) -> int:
    """Gửi ngay, trả số người nhận. Không gọi bên trong transaction."""
    if problem := mail_problem():
        raise MailProblem(problem)
    addresses = recipients(order)
    if not addresses:
        raise MailProblem("Chưa có người nhận nào có địa chỉ email.")
    deliver(build_message(order, addresses), f"phiếu {order.code}")
    return len(addresses)


def deliver(message: EmailMessage, source: str) -> None:
    """`source` là mã để ghi log; không ghi tiêu đề thư vì nó chứa nội dung người dùng nhập."""
    try:
        message.send()
    except (SMTPException, OSError) as error:
        logger.exception("Không gửi được email của %s", source)
        raise MailProblem("Máy chủ email không nhận thư. Thử lại sau.") from error


def notify_after_commit(pk: int) -> None:
    """Chạy sau khi trạng thái đã ghi xong, nên lỗi gửi thư chỉ được ghi vào log."""
    from .models import WorkOrder

    if mail_problem():
        return
    order = WorkOrder.objects.select_related("status", "asset", "assignee", "approver").get(pk=pk)
    try:
        notify_work_order(order)
    except MailProblem as problem:
        logger.warning("Phiếu %s: %s", order.code, problem)


def build_message(order: WorkOrder, addresses: list[str]) -> EmailMessage:
    lines = [
        f"Phiếu: {order.code} {order.name}",
        f"Trạng thái: {order.status}",
        f"Tài sản: {order.asset}",
        f"Người giải quyết: {order.assignee or 'chưa giao'}",
        f"Bắt đầu dự kiến: {moment(order.planned_start)}",
        f"Kết thúc dự kiến: {moment(order.planned_end)}",
    ]
    if order.overview:
        lines += ["", order.overview]
    # Xuống dòng trong tiêu đề thư bị coi là chèn thêm header.
    subject = " ".join(f"[{order.code}] {order.status}: {order.name}".split())
    return EmailMessage(subject, "\n".join(lines), to=addresses)


def moment(value: object) -> str:
    return f"{timezone.localtime(value):%d-%m-%Y %H:%M}" if value else "chưa có"  # type: ignore[arg-type]
