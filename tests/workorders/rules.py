"""Bảng chuyển trạng thái và khoá trường, chép tay từ reference-rules.md, độc lập với mã chính."""

from __future__ import annotations

STATUSES = (1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16)
EXCEPT_DRAFT = tuple(code for code in STATUSES if code != 4)
EXCEPT_DRAFT_AND_CANCELLED = tuple(code for code in EXCEPT_DRAFT if code != 8)

# hành động: (từ, sang, quyền)
ACTIONS: dict[str, tuple[tuple[int, ...], int, str]] = {
    "check_before_open": ((2, 4), 15, "wo_check_before_open"),
    "open": ((15,), 1, "wo_open"),
    "start": ((1, 12, 13, 14), 6, "wo_start"),
    "request_close": ((6,), 9, "wo_request_close"),
    "close": ((9,), 7, "wo_close"),
    "refuse_close": ((9, 16), 14, "wo_close"),
    "check_before_close": ((16,), 9, "wo_check_before_close"),
    "bypass": (EXCEPT_DRAFT_AND_CANCELLED, 8, "wo_bypass"),
    "back_to_progress": ((3, 7), 6, "wo_back_to_progress"),
    "reopen": ((3, 7), 1, "wo_reopen"),
    "to_draft": (EXCEPT_DRAFT, 4, "wo_to_draft"),
    "close_history": ((2, 4), 7, "wo_close"),
    "request_reassign": ((1, 6), 11, "wo_reassign_request"),
    "approve_reassign": ((11,), 12, "wo_reassign_approve"),
    "refuse_reassign": ((11,), 13, "wo_reassign_approve"),
}


def permission_for(action: str, source: int) -> str:
    if (action, source) == ("refuse_close", 16):
        return "wo_check_before_close"
    return ACTIONS[action][2]


_NAME = {1, 3, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16}
_IMAGE = {3, 7, 8, 9, 11, 12, 13, 14, 15, 16}
_RECORDS = {1, 3, 7, 8, 11, 12, 13, 14}
_PROJECT = {3, 7, 8, 9, 11, 12, 13, 14}
_PLANNED = {1, 3, 6, 7, 8, 9, 12, 13, 14}
_ERROR = {3, 7, 8, 12, 13, 14}
_CONTENT = {3, 7, 8, 9, 12, 13, 14}
LOCKS: dict[str, set[int]] = {
    "name": _NAME,
    "asset": _NAME,
    "related_assets": _NAME,
    "image": _IMAGE,
    "progress": _IMAGE,
    "records_downtime": _RECORDS,
    "records_breakdown_analysis": _RECORDS,
    "project": _PROJECT,
    "maintenance_type": _PLANNED,
    "planned_start": _PLANNED,
    "planned_end": _PLANNED,
    "error_type": _ERROR,
    "error_level": _ERROR,
    "downtime_type": _ERROR,
    "priority": _CONTENT,
    "work_order_type": _CONTENT,
    "overview": _CONTENT,
    "description": _CONTENT,
    "tasks": _CONTENT,
    "assignee": {3, 6, 7, 8, 9, 12, 13, 14, 16},
    "approver": {3, 7, 8, 9, 12, 13, 14, 16},
    "supplier": {7},
    "actual_start": _ERROR,
    "actual_end": _ERROR,
    "files": _ERROR,
    "downtime_from": {1, 3, 7, 8, 12, 13, 14},
    "downtime_to": {1, 3, 7, 8, 12, 13, 14},
    "repair_time": {1, 3, 7, 8, 12, 13, 14},
    "task_groups": {1, 3, 7, 8, 9, 12, 13, 14},
    "parts": _PROJECT,
    "costs": _PROJECT,
    "meter_when_done": _PROJECT,
    "email_recipients": _PROJECT,
    "completion_notes": set(),
    "problem": set(),
    "cause": set(),
    "solution": set(),
}
