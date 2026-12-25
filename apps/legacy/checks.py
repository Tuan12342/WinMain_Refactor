"""Một mục đối chiếu và cách so hai tập bản ghi."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

SHOWN = 20
"""Số chỗ lệch in ra cho mỗi mục."""


@dataclass
class Check:
    name: str
    expected: int
    actual: int
    wrong: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.expected == self.actual and not self.wrong


def compare(name: str, expected: Mapping[Any, Any], actual: Mapping[Any, Any]) -> Check:
    wrong = [f"{key}: thiếu" for key in expected.keys() - actual.keys()]
    wrong += [f"{key}: thừa" for key in actual.keys() - expected.keys()]
    wrong += [
        f"{key}: {differences(expected[key], actual[key])}"
        for key in expected.keys() & actual.keys()
        if expected[key] != actual[key]
    ]
    return Check(name, len(expected), len(actual), sorted(wrong))


def differences(expected: Any, actual: Any) -> str:
    """Chỉ nêu tên cột bị lệch: báo cáo không chép nội dung bản ghi."""
    if isinstance(expected, dict):
        return ", ".join(key for key, value in expected.items() if actual[key] != value)
    return "khác giá trị"


def compare_sets(name: str, expected: set[Any], actual: set[Any]) -> Check:
    return compare(name, dict.fromkeys(expected, True), dict.fromkeys(actual, True))
