"""Các nút chuyển trạng thái của yêu cầu: từ đâu, tới đâu, ai được bấm."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .states import State

if TYPE_CHECKING:
    from apps.accounts.models import User

    from .models import RepairRequest


@dataclass(frozen=True)
class Action:
    key: str
    label: str
    source: State
    target: State
    placement: str
    confirm: str = ""


SUBMIT = Action("submit", "Gửi yêu cầu", State.DRAFT, State.NEW, "main")
CREATE_ORDER = Action("create_order", "Tạo phiếu công việc", State.NEW, State.REQUESTED, "main")
TO_DRAFT = Action(
    "to_draft",
    "Trở về nháp",
    State.NEW,
    State.DRAFT,
    "more",
    "Yêu cầu ra khỏi hàng chờ duyệt cho tới khi được gửi lại.",
)
CANCEL = Action(
    "cancel",
    "Huỷ yêu cầu",
    State.NEW,
    State.CANCELED,
    "more",
    "Yêu cầu bị khoá và không mở lại được. Cần xử lý tiếp thì phải gửi yêu cầu mới.",
)
ACTIONS = {action.key: action for action in (SUBMIT, CREATE_ORDER, TO_DRAFT, CANCEL)}


def can_resolve(user: User) -> bool:
    """Từ Nhân viên bảo trì trở lên: đúng những người lập được phiếu công việc."""
    return user.has_perm("workorders.add_workorder")


def is_allowed(action: Action, req: RepairRequest, user: User) -> bool:
    if not user.has_perm("repair_requests.change_repairrequest"):
        return False
    if action is SUBMIT or can_resolve(user):
        return True
    # Người gửi rút lại được yêu cầu của chính mình để sửa.
    return action is TO_DRAFT and req.created_by_id == user.pk


def available(req: RepairRequest, user: User) -> list[Action]:
    return [
        action
        for action in ACTIONS.values()
        if action.source == req.state and is_allowed(action, req, user)
    ]
