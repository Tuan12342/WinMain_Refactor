from __future__ import annotations

from datetime import date

import pytest

from apps.assets.durations import days_since

pytestmark = pytest.mark.fr("FR-013")
TODAY = date(2026, 12, 23)


@pytest.mark.parametrize(
    ("since", "today", "expected"),
    [
        (date(2021, 6, 23), TODAY, 2009),
        (date(2020, 2, 29), date(2021, 2, 28), 365),
        (date(2020, 2, 28), date(2020, 3, 1), 2),
        (date(2026, 12, 22), TODAY, 1),
        (TODAY, TODAY, 0),
        (date(2026, 12, 24), TODAY, None),
        (None, TODAY, None),
    ],
)
def test_days_since(since: date | None, today: date, expected: int | None) -> None:
    assert days_since(since, today) == expected
