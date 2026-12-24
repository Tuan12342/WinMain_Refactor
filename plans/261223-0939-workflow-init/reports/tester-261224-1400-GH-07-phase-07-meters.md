# Phase 7 (meters): test report

**Verdict: FAIL.** Meter charts do not draw at all; e2e is red.

## Runs

| Run | Result |
|---|---|
| Unit: assets, accounts, catalogs | 492 passed |
| Unit: core, meters, repair_requests, workorders (before new tests) | 754 passed |
| `tests/meters` with 6 new tests | 51 passed |
| E2E: meter, login, admin, asset | **10 failed**, 22 passed, **6 errors** (teardown) |
| E2E: repair request, work order form and list | 33 passed, 1 skipped (mouse drag) |
| E2E: meter + asset with 2 patched files mounted | 24 passed |
| One meter e2e rerun alone, real code | fails the same way (not load) |
| ruff check, ruff format, mypy, makemigrations --check | clean |

makemigrations warned that DB `q7_st` did not exist (history check skipped); it reported "No changes detected".
Coverage percentage not measured.

## Defects

### Critical
1. **Charts never draw.** `static/js/timeline.js:14` declares global `function top()`, which collides with `window.top`: `Identifier 'top' has already been declared`. The whole script is rejected. Affects the meter page and `/lists/meter-readings/?view=chart`.
   - Repro: open either page, check console. All 8 meter e2e cases fail.
   - Fix: rename (e.g. `headroom`, also lines 23 and 89). Verified on a mounted copy.

### High (stale test, not an app bug)
2. `tests/e2e/test_asset_flow.py:124` still expects "Chưa dùng được", the placeholder phase 7 removed. Fails desktop and mobile. Replacing with "Chưa có thông số nào" passes (verified on a mounted copy). Not edited in repo.

### Medium: HTTP 500 on difference overflow (NUMERIC(18,3))
Transaction rolls back, no data damaged.

3. Quick update. Enter `999999999999999.999`, then `-999999999999999.999` on `/meters/<pk>/`. `ValueError: 'ReadingForm' has no field named 'difference'`. `apps/meters/services.py:65` raises a field-keyed error; `apps/meters/base_views.py:49` `add_error(None, ...)` cannot take it.
4. Edit/delete. `DataError: numeric field overflow` from `apps/meters/services.py:115` (`.update(difference=...)` is unvalidated).
   - Delete: enter `600000000000000`, `0`, `-600000000000000`; delete the middle one.
   - Edit: enter `600000000000000` twice; edit the second to `-600000000000000`.
   - Edit of an earlier row overflowing the next row's difference does the same.

Multi-entry and CSV do not 500, but the message ("tối đa 18 số" for the difference) is confusing.

### Low
5. Hand-crafted POST `read_at=9999-12-31T23:59-12:00` gives 500 `DataError: timestamp too large`. `apps/core/forms.py` `refuse_ancient` has no upper bound (shared by other date-time forms). Browser inputs do not send offsets.
6. Far-future dates (year 9999) are accepted, quick entry and CSV. Grouping by day / last read date then gives a group that returns 404 on opening (`parse_day` caps at 2200, `apps/core/lists/dates.py:21`).

## Probes that held
- NaN, Infinity, 1e999, too many digits/decimals, NUL, year 0001, huge pks, odd or repeated `meter=`, bad dates: form error, 404 or ignored.
- Site isolation: pages, POSTs, chatter, export, lookup, timeline JSON, group, search, CSV import. No leak.
- Meter moved to another Site: old Site gets 404 and empty timeline; new Site sees old asset path redacted.
- Races: add vs delete (both orders, first and last row), edit vs delete, double delete, first reading vs delete meter. Chain stayed consistent.

## Acceptance criteria

| Criterion | Result |
|---|---|
| FR-050, FR-051 have passing tests | **Not met**: FR-051 browser tests fail (defect 1) |
| Single entry point for new readings | Met: only `record_reading` creates them; other creator is `apps/meters/demo.py` (`bulk_create`) |
| Legacy sequence, backdated, disabled, edit recompute | Pass |
| 2,400 points under 1 s; JSON endpoint isolation | Server test passes; browser test passes only with defect 1 patched |

## Tests added
`tests/meters/test_leaks_races_and_demo.py` (6 cases): meter log redaction after Site move; export isolation (2 lists); concurrent add vs delete (2 orders); `create_meters` consistency.

No failing tests committed for defects 3-6; add them with the fixes.

## Notes
- `seed_demo` not run on the dev DB. Its existing tests (DEBUG guard, rerun refusal, full run) passed, so `create_meters` also ran there.
- `apps/meters/demo.py:30` always creates new units, so a catalog that already has "Giờ" gets a duplicate.
- `test-results/meter-*.png` now come from patched and rerun runs.
- Empty-looking stray folder `C:` in the repo root, dated 2026-12-23 (before this session); left alone.

## Unresolved questions
- Should values or reading dates have a sane limit (rejects defects 3-6 at input)?
