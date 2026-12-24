# Phase 7 (meters): code review

**Score 8.5/10. PASS for merge quality. 0 critical, 2 high, 5 medium, 5 low.** Fix the two high findings before calling the phase done.

## Scope

- Range: HEAD (7c560a3) to working tree, untracked included.
- File coverage: 93 changed = 76 reviewed + 17 skipped.
- Reviewed: all 32 tracked and 40 untracked paths outside `plans/`; in `plans/`: `data-model.md`, `reference-rules.md`, `phase-07-meters.md`, the tester report. `phase-08-*.md` (unchanged) was read for the entry point.
- Skipped: 17 other `plans/` paths (generated state, other phases), out of scope per the brief. No source file skipped.
- Not rerun: full unit and e2e suites, ruff, mypy. Those results are as given in the brief.
- Reproductions: scratch tests in a separate test database; ECharts run in Node with the real `timeline.js` options.

## High

### H1. A reading older than the last 20 entries cannot be corrected or deleted from the UI
- `apps/meters/panels.py:47`, `templates/meters/detail.html:67`, `apps/meters/list_definitions.py:86`
- Edit and delete links exist only in the 20-row table on the meter page. Rows in "Lịch sử thông số" link back to that page.
- Scenario: a 25-row CSV has a typo in row 1. The `meter_entry` user can see the row in the list but finds no way to fix it, except by typing `/meters/readings/<pk>/`.
- The list and its export have no notes column either, so notes of older readings cannot be read.
- **Reproduced**: 25 readings; no fix link and no note for the first one on the meter page, list view or chart view. The direct URL returns 200.
- Fix: page the history table on the meter page, or give list rows a link to the reading for users with `meter_entry`. Add a "Ghi chú" column to the list.

### H2. Panels of the multi-meter chart do not share a time axis
- `static/js/timeline.js:34-38`
- Each unit has its own `xAxis` with `min: "dataMin"`, `max: "dataMax"`, computed from that panel's series only. KB-09 and the comment at line 1 promise one shared axis.
- Scenario: running hours cover Jan-Dec, vibration covers Nov-Dec. The panels are stacked as if aligned, so a vibration peak appears under the wrong month.
- **Reproduced**: with those ranges, 2026-12-01 is drawn at x=859 px in panel 1 and x=555 px in panel 2.
- Fix: compute the min and max time over all series once and set both on every axis. Add a test with different ranges; the current e2e data uses the same dates for every meter.

## Medium

### M1. A legacy meter with a duplicate name cannot be disabled or edited
- `apps/meters/services.py:162`
- `update_meter` checks the name on every save. Assumption 18 keeps legacy duplicates and assumption 17 says to disable instead of delete.
- **Reproduced**: unticking "Cho phép nhập" on one of two same-named meters returns "Tài sản này đã có thông số cùng tên"; the meter stays enabled.
- Fix: call `_check_name` only when `name` or `asset` really changes.

### M2. Multi-entry silently drops a typed value
- `apps/meters/reading_views.py:43`, `apps/meters/forms.py:131`
- The POST rebuilds the field list from meters enabled now. A value for a meter disabled (or moved) after the page opened is ignored.
- **Reproduced**: two values sent, one meter disabled in between; the reply is "Đã ghi 1 lần đọc." with no warning.
- `test_entry_is_all_or_nothing` covers only the later window, after validation.
- Fix: in POST, look for non-empty `value_<pk>` keys outside `self.meters` and return a form error.

### M3. A stale edit form overwrites a newer correction
- `apps/meters/reading_views.py:61`, `apps/meters/services.py:79`
- All three fields are always written. User A corrects 5 to 9; user B, whose form still shows 5, adds a note and saves; the value returns to 5.
- **Reproduced.** The meter log records it, but nobody is warned.
- The same path drops seconds: the input has minute precision, so editing only the value changes `read_at` from 08:00:42 to 08:00:00, and the log does not show it (reproduced).
- Fix: write only `form.changed_data`, as `MeterForm.save` does. Optionally carry `updated_at`, as work orders do.

### M4. A 1,000-row import holds the global asset-tree lock for about 15 s
- `apps/meters/services.py:49-69`
- **Measured** on this dev machine: 5.7 s checking, then 14.6 s writing under the lock, about 10 statements per row. During the write, every other reading, work order creation and asset tree change waits.
- Phase 8 adds rule evaluation per row, so this grows.
- Fix: `clean_fields(exclude=[...])` for `meter`, `created_by`, `updated_by` removes three queries per row. For more, add a batch path that locks and checks scope once.

### M5. Entry point for phase 8: suitable, with one trap
- `apps/meters/services.py:67-69`
- The lock order (tree, meters by id, then work order) suits `create_work_order`, and one transaction covers the whole call.
- Trap: `refresh_last` updates by queryset, so `reading.meter` still holds the old values where the rules will be called. **Reproduced**: `reading.meter.last_value` is 5 while the database has 9.
- Fix: also set the values on the instance in `refresh_last`.
- For phase 8: run rules in a savepoint; do not check work order permissions of the person entering; have the scheduler take the tree lock before rule rows; decide how the views report created work orders, since the function returns only the reading.

## Low

- **L1. The CSV pre-lock is untested.** `apps/meters/list_definitions.py:132`. With `prepare=lock_imported` removed, all 7 tests in `test_import_and_races.py` pass (reproduced). `test_opposite_orders_do_not_deadlock` calls `lock_meters` itself. The tree lock already serialises writers, so there is no deadlock today. Test through `save_table`, or state that the tree lock is the guarantee.
- **L2. Blank chart if ECharts fails to load.** `static/js/timeline.js:118`. `show()` is outside the `try`, so the loading text clears and no error or retry appears. From reading; not reproduced. Move `show()` inside the `try`.
- **L3. No `max` on date inputs.** `apps/core/forms.py:40` sets `min` only, so the new 2200 limit is reported only after submit.
- **L4. Misleading empty text.** `templates/meters/asset_block.html:19` says "Chưa có thông số nào" to someone without `view_meter`. No built-in role is affected.
- **L5. File length.** `tests/meters/test_pages.py` has 207 lines (limit 200). The 205-line migration is generated.

## Behaviour changes (facts, not findings)

- All forms with dates: years after 2200 are now refused; before, only years before 1900 were (`apps/core/forms.py:35`). A record already holding such a date must have it corrected before that form saves.
- Asset deletion: refused when the asset has meters (`apps/assets/services.py:187`).
- Import templates: columns follow `field_order` (`apps/core/imports/spec.py:36`). For existing imports this affects asset categories: the parent column now comes first. Older files still load, because columns match by header.
- Asset tab "Thông số/Sự kiện": meters now come before events, replacing the placeholder.
- `money` output is unchanged by the move to `trimmed`.

## Checked and sound

- Last, previous and difference by entry order, including edits and deletes of first, middle and last rows. Only the changed row and the next one need recomputing, and that is what happens.
- Every write locks first, then rereads within the user's Site.
- Permission and Site scope on pages, POSTs, timeline JSON, export, lookup, chatter, asset tab and CSV. No leak found, including through stored names after a Site move.
- Timeline with 20,000 rows: 5,000 points in 0.11 s, 12 queries. Meter page with 20 readings: 13 queries.
- No inline script; the chart tooltip uses rich text, so meter names are not parsed as HTML and CSP holds.

## Acceptance criteria

| Criterion | Status |
|---|---|
| FR-050 has passing tests | Met. H1 limits correction of older readings |
| FR-051 has passing tests | Tests pass; KB-09's shared time axis is not met (H2) |
| Single entry point for new readings | Met; only demo data bypasses it |
| Legacy sequence, backdated, disabled, edit recompute | Met |
| 2,400 points under 1 s; Site isolation of the JSON | Met |

## Test coverage gaps

| Area | Type | Priority |
|---|---|---|
| Chart panels with different date ranges (H2) | e2e or JS | HIGH |
| Reaching and fixing an old reading (H1) | unit | HIGH |
| Editing a legacy duplicate (M1), meter disabled before POST (M2), stale edit (M3) | unit | MEDIUM |
| CSV lock wiring (L1) | unit | LOW |

## Scoring

| Criterion | Score | Evidence |
|---|---|---|
| Correctness (25%) | 7.5 | Core arithmetic and races sound; H1, H2, M1-M3 |
| Security (25%) | 9.5 | No scope or permission gap found |
| Maintainability (20%) | 9 | Small modules, clear service layer |
| Performance (15%) | 7.5 | Fast reads; M4 |
| Test coverage (10%) | 8.5 | Strong race and isolation tests; gaps above |
| Code style (5%) | 9 | Consistent; L5 |
| **Weighted total** | **8.5** | **PASS** |

## Set aside

- Future reading dates are accepted: assumption 20.
- Changing a meter's unit after readings exist is allowed and logged; no rule covers it.
- `apps/meters/demo.py` bypasses `record_reading`: demo data only.

## Unresolved questions

1. Should importing historical readings trigger meter rules in phase 8? As planned, every CSV row would.
2. Should a meter's unit be fixed once it has readings? Thresholds in phase 8 depend on it.

`mark-evidence.cjs` was not run: the brief allows writing only this report. The code-review gate is still open.
