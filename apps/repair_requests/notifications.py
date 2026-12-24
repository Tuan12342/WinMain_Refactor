"""Email thông báo của yêu cầu (FR-072). Dùng chung công tắc và cách gửi với phiếu."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from django.core.mail import EmailMessage

from apps.workorders.notifications import MailProblem, deliver, mail_problem, moment, work_emails

if TYPE_CHECKING:
    from .models import RepairRequest

logger = logging.getLogger(__name__)


def recipients(req: RepairRequest) -> list[str]:
    """Người được chọn, người phát hiện và người giải quyết; bỏ trùng, bỏ người đã nghỉ
    và người không còn thấy yêu cầu."""
    people = [*req.email_recipients.all(), req.detected_by, req.assignee]
    return list(dict.fromkeys(work_emails(people, req.asset)))


def notify_after_commit(pk: int) -> None:
    """Chạy sau khi trạng thái đã ghi xong, nên lỗi gửi thư chỉ được ghi vào log."""
    from .models import RepairRequest

    if mail_problem():
        return
    req = RepairRequest.objects.select_related("asset", "detected_by", "assignee").get(pk=pk)
    addresses = recipients(req)
    if not addresses:
        return
    try:
        deliver(build_message(req, addresses), f"yêu cầu {req.pk}")
    except MailProblem as problem:
        logger.warning("Yêu cầu %s: %s", req.pk, problem)


def build_message(req: RepairRequest, addresses: list[str]) -> EmailMessage:
    lines = [
        f"Yêu cầu sửa chữa: {req.name}",
        f"Tình trạng: {req.state_badge}",
        f"Tài sản: {req.asset}",
        f"Ngày phát sinh: {moment(req.arising_at)}",
        f"Người phát hiện: {req.detected_by}",
        f"Người giải quyết: {req.assignee or 'chưa giao'}",
        "",
        req.detail,
    ]
    # Xuống dòng trong tiêu đề thư bị coi là chèn thêm header.
    subject = " ".join(f"[Yêu cầu sửa chữa] {req.state_badge}: {req.name}".split())
    return EmailMessage(subject, "\n".join(lines), to=addresses)
