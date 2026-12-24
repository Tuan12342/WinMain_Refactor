# Code review: phase 9 (reports, print, dashboard, export log)

Range: working tree against `a75f045`, untracked files included. Review by reading, plus one read-only shell check; no pytest run.

**Score 8.8/10, PASS. Critical 0, High 0, Medium 3, Low 6.**

## Medium

### M-1. A lifetime limit of 0 filters the rows but is missing from the file and the export log
`apps/reports/forms.py:41`: `value in (None, "", False)` is also true for `0`, because `0 == False`.
- Scenario: export the lifetime report with "Tuổi thọ đến (năm)" = 0. `rows.py:93` applies the limit, but the Excel heading and `ExportLog.detail` do not mention it. The file looks like the full branch.
- Confirmed in the container: `years_from=0&years_to=0` gives `cleaned_data` 0/0 and no summary line for either.
- Fix: `if value is None or value is False or value == "" or (isinstance(value, QuerySet) and not value): continue`. Assert the heading and log in `test_zero_year_is_a_real_limit`.

### M-2. Someone promoted to approver later never gets the "Chờ tôi duyệt" tile
`apps/core/dashboard.py:48,59-69`: one flag, `dashboard_ready`, covers all default tiles.
- Scenario: a maintenance staff member opens the home page and gets two tiles; the flag is set. An admin then makes them team leader with `wo_open`. The approval tile is never created and nothing says so. The phase file asks for this tile "khi có quyền tương ứng".
- Fix: record which default tiles were offered (for example a JSON list of keys on the user) and offer only new ones. Tiles the user removed still stay away. Or record the current behaviour as an assumption in `reference-rules.md` section 6.

### M-3. Chart tile: "Xem số liệu" does not lead to the figures
`templates/core/tile.html:28-30`, `apps/core/dashboard.py:129`. The chart is `aria-hidden`, so this link is the only text alternative. It uses the saved view, normally `view=list`, which shows rows and not the figures per bar.
- Scenario: switch "Quá hạn" to a chart. A screen reader user gets only the total, and the link opens the order list.
- The tile also draws at most 20 bars (`bars.py:44`) without the note that `lists/chart.html` shows, so downtime by asset can be cut silently.
- Fix: for chart tiles build the link with `state.url(**state.rejected, view="chart")`, and show the "mục lớn nhất" note when `drawn` is shorter than `bars`.

## Low

- **L-1. Test that checks nothing.** `tests/core/test_dashboard.py:106-108`: the assertion sits under `if "chart" not in displays`, but the `assets` list has `chart_group="category"` (`asset_lists.py:103`), so it never runs. Refusing a chart on a list without one is untested. Use a list with no `chart_group`, such as meters, and drop the `if`.
- **L-2. Pinning from a list loses the current view.** `saved_views.py:133-134` redirects to the pinned filter, so unsaved conditions on screen are dropped. Send the current query string and return to it, as the create view does.
- **L-3. Unpin then pin from the list turns a chart or count tile into a list.** The toolbar sends no `display`, and `saved_views.py:132` falls back to `LIST`. Fall back to `saved.pin_display`.
- **L-4. Hidden tiles count towards the limit of 12.** `dashboard.py:80-83` counts tiles on lists the user can no longer open. They are not on the home page, and `open_list` returns 403, so the user cannot unpin them. Count `len(pinned(user))` instead.
- **L-5. Pinned state is shown by colour only** in the saved filter menu (`toolbar.html:19`, `dashboard.css:86`). Screen readers get a label; sighted users get only blue against grey. Use a filled or crossed pin icon, or text.
- **L-6. A missing font, stylesheet or logo gives a broken PDF without an error.** WeasyPrint swallows fetch errors by default. Use `StaticOnlyFetcher(fail_on_errors=True)` at `pdf.py:37`.

## Checked, no defect found

- **Site isolation:** every report, M1, M2 and its candidates, and tiles start from `visible_to`. Choice fields for assets and orders are scoped; a foreign id gets the same message as a missing one. Employees are visible to every role by rule.
- **Permissions:** reports need `view_workorder`, lifetime also `view_asset`; the print status set matches section 3 (2, 3, 4, 7, 8, 15). Pin actions only reach the user's own filters.
- **Export log:** only holders of `view_all_sites` see other people's rows, and the list needs `view_exportlog` (admin). List Excel, M1, M2, M3-M5 and lifetime all call `log_export`.
- **Locking:** `ensure_defaults`, `pin` and `move` lock the user row; two first visits create one set of tiles. Creating tiles on GET is idempotent.
- **Dates:** both end days are included, in local time; years are limited to 1900-2200. Month arithmetic matches `years_months`, including month ends and 29 February.
- **PDF:** the fetcher refuses http, ftp, data, `file://host` and paths outside `static/`, including encoded `..`. User text is escaped.
- **Excel:** text always goes through `write_string`, so `=` stays text.
- **Queries:** no N+1 in M3-M5 or lifetime; `parent_name` comes from `full_name`.
- **Oversized ids and NUL** in the M4 form give form errors, not a 500.
- **floor-guard:** 5 new suppressions, all justified: S101 moved with its code, SIM115 as in the existing exporter, three in tests.

## Behaviour changes

- Home page: before, a fixed empty state; after, pinned tiles, with defaults created on the first visit (`apps/core/views.py:23`).
- List Excel export: before, no trace; after, one `ExportLog` row per export (`apps/core/lists/data_views.py:81`).
- `chart.js`: before, only `#chart`; after, every `[data-bars]`. `lists/chart.html` has that attribute.

## Set aside

- `asset.parent_name` prints ancestors above the user's Site root. Existing screens already do this.
- Rows, totals and log count are separate queries, so an edit during an export can make them differ slightly.
- Choice of date field for M3-M5 and the unbuilt `report_work_order_periodic.ods`: for the user to confirm at acceptance.

## Test Coverage Gaps

| File | Test needed | Priority |
|---|---|---|
| `apps/reports/forms.py` | limit 0 appears in heading and log | MED |
| `apps/core/dashboard.py` | role granted after the first visit | MED |
| `apps/core/dashboard.py` | chart refused on a list without one (L-1); hidden tiles and the limit | LOW |

## Scoring

| Criterion | Score | Evidence |
|---|---|---|
| Correctness | 8 | M-1, M-2 |
| Security | 9.5 | scoping, fetcher and escaping hold |
| Maintainability | 9 | small modules, shared writer |
| Performance | 9 | streamed rows, no N+1 |
| Test coverage | 8.5 | broad, but L-1 is empty; percentage not measured |
| Code style | 9 | consistent |
| **Weighted** | **8.8** | **PASS** |


## Coverage

104 changed paths = 74 reviewed + 30 skipped.

- Reviewed: all changed Python, templates, CSS, JavaScript, migrations, config and tests; `docs/project-architecture.md`, `VERSIONS.md`, the phase file, `reference-rules.md`, the field checklist, the tester report (first 90 lines), and one screenshot (`home-tiles-375.png`).
- Skipped, binary or generated (12): seven other screenshots, `report-logo.png`, two `complete-*.woff2`, `icons.svg`, `uv.lock`.
- Skipped, not read (18): the other changed files under `plans/`, which are workflow state, older phase files, `data-model.md` and generated reports.
- Not done: pytest and browser tests, opening a generated PDF or Excel file, comparison with the original `.ods`/`.odt` templates. The tester's two failures look fixed in the code (`pdf.py:14`, the `Print-Sans` assertion) but were not re-run here.

## Resolution (main session)

All 3 medium and 6 low findings were fixed with tests after this review. Default tiles are now tracked per tile in `User.offered_tiles`, so a later promotion adds the approval tile once. `scripts/check.sh` and the e2e suite were re-run on the final code.
