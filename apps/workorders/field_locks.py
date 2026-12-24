"""Trường nào của phiếu bị khoá ở trạng thái nào. Nguồn: reference-rules.md mục 3."""

from __future__ import annotations

FIELD_LOCKS: dict[tuple[str, ...], frozenset[int]] = {
    ("name", "asset", "related_assets"): frozenset({1, 3, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16}),
    ("image", "progress"): frozenset({3, 7, 8, 9, 11, 12, 13, 14, 15, 16}),
    ("records_downtime", "records_breakdown_analysis"): frozenset({1, 3, 7, 8, 11, 12, 13, 14}),
    ("project",): frozenset({3, 7, 8, 9, 11, 12, 13, 14}),
    ("maintenance_type", "planned_start", "planned_end"): frozenset({1, 3, 6, 7, 8, 9, 12, 13, 14}),
    ("error_type", "error_level", "downtime_type"): frozenset({3, 7, 8, 12, 13, 14}),
    # `tasks` là các dòng công việc.
    ("priority", "work_order_type", "overview", "description", "tasks"): frozenset(
        {3, 7, 8, 9, 12, 13, 14}
    ),
    ("assignee",): frozenset({3, 6, 7, 8, 9, 12, 13, 14, 16}),
    ("approver",): frozenset({3, 7, 8, 9, 12, 13, 14, 16}),
    ("supplier",): frozenset({7}),
    # `files` là tài liệu đính kèm.
    ("actual_start", "actual_end", "files"): frozenset({3, 7, 8, 12, 13, 14}),
    ("downtime_from", "downtime_to", "repair_time"): frozenset({1, 3, 7, 8, 12, 13, 14}),
    ("task_groups",): frozenset({1, 3, 7, 8, 9, 12, 13, 14}),
    # `parts`, `costs` là các dòng vật tư, chi phí khác.
    ("parts", "costs", "meter_when_done", "email_recipients"): frozenset(
        {3, 7, 8, 9, 11, 12, 13, 14}
    ),
    ("completion_notes", "problem", "cause", "solution"): frozenset(),
}


def locked_fields(status_code: int) -> frozenset[str]:
    return frozenset(
        name for names, statuses in FIELD_LOCKS.items() if status_code in statuses for name in names
    )


def is_locked(name: str, status_code: int) -> bool:
    return name in locked_fields(status_code)
