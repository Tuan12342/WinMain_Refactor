"""Trạng thái của yêu cầu và trường nào khoá ở trạng thái nào. Nguồn: phase 6 của kế hoạch P1."""

from __future__ import annotations

from dataclasses import dataclass

from django.db.models import TextChoices


class State(TextChoices):
    """Giá trị giống site cũ để nạp dữ liệu không phải đổi."""

    DRAFT = "draft", "Bản nháp"
    NEW = "new", "Yêu cầu mới, chờ duyệt"
    REQUESTED = "requested", "Chờ thực hiện"
    # Chỉ để nhận dữ liệu cũ: không có nút nào dẫn tới đây.
    IN_PROGRESS = "inprogress", "Đang thực hiện"
    CLOSED = "closed", "Đã hoàn thành"
    CANCELED = "canceled", "Đã huỷ"


@dataclass(frozen=True)
class StateBadge:
    """Cột kiểu `badge` của danh sách cần `code` để chọn màu và chữ để hiện."""

    code: str
    label: str

    def __str__(self) -> str:
        return self.label


# Người gửi đã khẳng định các thông tin này; muốn sửa phải đưa yêu cầu về nháp.
DRAFT_ONLY = frozenset({"name", "asset", "code", "arising_at", "detected_by", "detail"})


def is_locked(name: str, state: str) -> bool:
    """`files` là tài liệu đính kèm, `parts` là các dòng vật tư."""
    if state == State.DRAFT:
        return False
    return state != State.NEW or name in DRAFT_ONLY
