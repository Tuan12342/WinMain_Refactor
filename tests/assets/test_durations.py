from __future__ import annotations

from datetime import date

import pytest

from apps.assets.durations import years_months

pytestmark = pytest.mark.fr("FR-013")
TODAY = date(2026, 12, 23)


@pytest.mark.parametrize(
    ("since", "today", "expected"),
    [
        (date(2021, 6, 23), TODAY, "5.06"),
        (date(2021, 6, 22), TODAY, "5.06"),
        (date(2021, 6, 24), TODAY, "5.05"),
        (date(2020, 2, 29), date(2021, 2, 28), "0.11"),
        (date(2020, 2, 29), date(2021, 3, 1), "1.00"),
        (date(2020, 2, 29), date(2024, 2, 29), "4.00"),
        (date(2016, 2, 23), TODAY, "10.10"),
        (TODAY, TODAY, "0.00"),
        (date(2026, 12, 24), TODAY, None),
        (None, TODAY, None),
    ],
)
def test_years_months(since: date | None, today: date, expected: str | None) -> None:
    assert years_months(since, today) == expected
