"""Bảng chuyển trạng thái phiếu. Nguồn: reference-rules.md mục 2."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from .statuses import Status

Placement = Literal["main", "side", "more"]
ALL = frozenset(Status)
DRAFT_CONSEQUENCE = (
    "Phiếu trở về chờ kiểm tra và phải đi lại từ đầu. Nếu phiếu đã đóng, tiến độ về 0 "
    "và dòng lịch sử dừng máy bị vô hiệu."
)
BYPASS_CONSEQUENCE = (
    "Phiếu được đóng ở trạng thái không hoàn thành và rời danh sách Chưa hoàn thành. "
    "Muốn làm tiếp phải trở về nháp. Dòng lịch sử dừng máy, nếu có, bị vô hiệu."
)


@dataclass(frozen=True)
class Transition:
    key: str
    label: str
    sources: frozenset[int]
    target: int
    perm: str
    confirm: str | None = None
    """Câu nêu hậu quả. Có thì giao diện phải hỏi lại trước khi làm."""
    placement: Placement = "main"
    """Nút chính, nút phụ đứng cạnh, hay nằm trong menu “Khác”."""
    needs_actual_dates: bool = False
    resets_progress: bool = False
    perm_by_source: Mapping[int, str] = field(default_factory=dict)
    """Trạng thái nguồn cần quyền khác với `perm`."""

    def permission(self, source: int) -> str:
        return f"accounts.{self.perm_by_source.get(source, self.perm)}"


# Thứ tự ở đây là thứ tự nút trên form.
TABLE = (
    Transition(
        "check_before_open",
        "Xác nhận đã kiểm tra, gửi duyệt mở",
        frozenset({2, 4}),
        15,
        "wo_check_before_open",
    ),
    Transition("open", "Xác nhận mở phiếu", frozenset({15}), 1, "wo_open"),
    Transition("start", "Thực hiện bảo trì", frozenset({1, 12, 13, 14}), 6, "wo_start"),
    Transition(
        "request_close",
        "Gửi yêu cầu đóng phiếu",
        frozenset({6}),
        9,
        "wo_request_close",
        needs_actual_dates=True,
    ),
    Transition(
        "check_before_close",
        "Xác nhận đã kiểm tra, gửi duyệt đóng",
        frozenset({16}),
        9,
        "wo_check_before_close",
    ),
    Transition(
        "close", "Xác nhận đóng phiếu", frozenset({9}), 7, "wo_close", needs_actual_dates=True
    ),
    Transition(
        "refuse_close",
        "Từ chối đóng phiếu",
        frozenset({9, 16}),
        14,
        "wo_close",
        placement="side",
        perm_by_source={16: "wo_check_before_close"},
    ),
    Transition("approve_reassign", "Đã phân công lại", frozenset({11}), 12, "wo_reassign_approve"),
    Transition(
        "refuse_reassign",
        "Từ chối phân công lại",
        frozenset({11}),
        13,
        "wo_reassign_approve",
        placement="side",
    ),
    Transition(
        "request_reassign",
        "Đề xuất phân công lại",
        frozenset({1, 6}),
        11,
        "wo_reassign_request",
        placement="more",
    ),
    Transition(
        "back_to_progress",
        "Trở về thực hiện",
        frozenset({3, 7}),
        6,
        "wo_back_to_progress",
        placement="more",
        resets_progress=True,
    ),
    Transition(
        "reopen",
        "Mở lại phiếu",
        frozenset({3, 7}),
        1,
        "wo_reopen",
        placement="more",
        resets_progress=True,
    ),
    Transition(
        "close_history",
        "Đóng phiếu lịch sử máy",
        frozenset({2, 4}),
        7,
        "wo_close",
        placement="more",
        needs_actual_dates=True,
    ),
    Transition(
        "to_draft",
        "Trở về phiếu nháp",
        ALL - {4},
        4,
        "wo_to_draft",
        confirm=DRAFT_CONSEQUENCE,
        placement="more",
    ),
    Transition(
        "bypass",
        "Huỷ phiếu (bỏ qua)",
        ALL - {4, 8},
        8,
        "wo_bypass",
        confirm=BYPASS_CONSEQUENCE,
        placement="more",
    ),
)
TRANSITIONS: dict[str, Transition] = {item.key: item for item in TABLE}
