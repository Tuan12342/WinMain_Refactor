# Code review: UI redesign (ViCem brand)

**Score 8.6/10. PASS. Critical: 0. High: 1 (fix before commit). Medium: 2. Low: 7.**

Reviewed by reading only. No test, container or browser was run by this review.

## Scope

- Range: `f4b8a2f` to working tree, including untracked files; limited to `apps/ templates/ static/ tests/ docs/ .gitignore`.
- File coverage: 65 changed = 65 reviewed + 0 skipped. About 743 lines added and 571 removed in tracked files, plus 1,232 lines in 19 new files.
- Out of range: `plans/`, `test-results*/`.
- **The tree moved during the review.** Eight files were saved at 14:18:00, after it began (`app.js`, `base.html`, `workorders/detail.html`, `app.css`, `list-frame.css`, `line-tables.css`, `order-form.css`, `selects.css`). Findings refer to the 14:18 version. The 1702 unit and 89 e2e results I was given may predate those edits.

## High

### H1. Asset and plan pages open already scrolled down
`static/js/app.js:33`

The 14:18 edit widened the selector to `.quick-tabs [aria-current], .order-tabs .active` and calls `scrollIntoView({ block: "nearest" })`. `block: "nearest"` still scrolls the page vertically when the element is off screen. `.order-tabs` is also used by `templates/assets/detail.html:58` and `templates/planning/detail.html:45`, where a full panel comes before the tabs.

- **Failure, asset page:** at 1366x768 the name, code, status fields and four image slots fill the first screen, so the tabs are below it and the page opens partly scrolled. At 375x812 six stacked fields, four facts and the gallery come first, so the page opens far down, with the title and any `role="alert"` error block off screen.
- **Also on phones:** the tabs are aligned to the bottom edge, under the fixed `.order-actions` bar.
- **Likely on reload:** a reader who has scrolled down to Trao đổi, or down a phone list, can be pulled back up to the tabs. Not reproduced.
- **Why tests miss it:** nothing asserts the scroll position after load.

Fix: move only the tab strip.

```js
const tab = document.querySelector(".quick-tabs [aria-current], .order-tabs .active");
if (tab) {
  const strip = tab.parentElement;
  strip.scrollLeft += tab.getBoundingClientRect().left - strip.getBoundingClientRect().left
    - (strip.clientWidth - tab.offsetWidth) / 2;
}
```

Add an e2e check that `window.scrollY === 0` after opening an asset page at both widths.

## Medium

### M1. Tab counts go stale after a kanban move
`static/js/kanban.js:48-69`, `templates/core/lists/tabs.html:3`

`place()` updates only the two column counters. The new tabs sit above the board in kanban view too.

- **Failure:** on `?view=kanban&preset=unfinished`, moving a card to "Đóng, Hoàn thành" leaves "Chưa hoàn thành" and "Đã hoàn thành" at the old numbers until reload. That breaks the rule that a tab's number equals the rows it opens.
- **Fix:** after a successful move, re-fetch the current URL and replace `.quick-tabs`, or return the counts in the move response. Hiding the counts after a move is the cheapest option.

### M2. The user guide sends most readers to a menu they do not have
`docs/user-guide.md:20`

It says to open **Xuất, nhập** and choose **Xuất Excel**. `templates/core/lists/head.html:10-18` shows that menu only when the list has an import and the user may import. Everyone else sees a plain **Xuất Excel** button, for example on Tồn kho or for a user without `add_workorder`.

Fix: "Bấm **Xuất Excel** (nếu bạn có quyền nhập dữ liệu thì nút này nằm trong **Xuất, nhập**)".

## Low

- **L1. Two primary buttons on the order page.** `templates/core/lines/form.html:12` with `templates/workorders/action_bar.html:3-4`. Adding or editing a part shows "Lưu vật tư" as primary beside the order's own primary button. It predates this work, but phase 3 demoted "Gửi bình luận" for exactly this reason. Make the line button plain, or record the exception.
- **L2. Dead property.** `ListState.is_filtered`, `apps/core/lists/state.py:185-187`. `page.html` was its only caller. Remove it.
- **L3. Mostly dead CSS.** `static/css/order-form.css:72-87`. `.order-summary dl`, `dl > div` and `dt` in `order-layout.css:98-111` override the layout rules for `.order-costs`, which now appears only inside the summary. Keep only the bold, tabular `dd` rule.
- **L4. Eleven unused icons.** `static/img/icons.svg`: `chart-bar`, `clipboard-check`, `clipboard-list`, `clock`, `components`, `id-badge-2`, `map-pin`, `refresh`, `sitemap`, `tools`, `user-check`. Only the old menu used them.
- **L5. Wrong description of direction C.** `docs/design-guidelines.md:83` calls it "danh sách chia đôi màn hình". `plan.md` and the brainstorm report (line 91) say "menu ngang".
- **L6. Breadcrumb separator can vanish.** `static/css/app.css:150`. A browser without support for `content: "›" / ""` drops the whole declaration, so group and item run together. Put `content: "›";` on the line before it.
- **L7. Sticky header reaches tables with no action column.** `static/css/line-tables.css`, rule `.line-table thead th:last-child`. Several read-only tables also use `.line-table`, for example `templates/assets/history_orders.html:4`, `templates/planning/history.html:4` and, without the fix permission, `templates/meters/detail.html:57`. If one scrolls sideways, its last heading stays put while the cells below it move. Mark the action heading with `line-actions` and target that.

## Behaviour changes (intended, for release notes)

- Work order table: 15 columns before, 6 two-line columns now (`apps/workorders/list_definitions.py:140-152`). Users can no longer click to sort by asset, maintenance type or project; old `sort=` links still work.
- Menu: five work order items removed and replaced by tabs (`apps/core/navigation.py`). `preset=` links still work.
- Work order date range: moved from the filter row into "Bộ lọc và nhóm" (`templates/core/lists/toolbar.html`).
- Phones, every list: the date range is hidden until "Bộ lọc và nhóm" is opened (`static/css/list-frame.css`).
- "Xoá bộ lọc": used to clear every preset, now keeps the current tab (`apps/core/lists/views.py:51`).
- Order page: "Về danh sách" replaced by the breadcrumb; `h1` is the order name, no longer its code (`templates/workorders/detail.html`).

## Focus areas checked

1. **Site scope and permissions: no problem found.** Tab counts start from `ListState.queryset`, hence `visible_to(user)`. The summary uses the scoped `source_request` and `source_plan`. The menu and "Gửi yêu cầu" test permissions, and the views were not changed.
2. **Filters, links, export: no problem found.** Sorting, Excel and dashboard tiles still use `columns`. The export log still uses `chips()` with no argument, so it records the tab condition. `reports/views.py` passes the third cell value that `row.html` now expects.
3. **Order fields: no problem found.** All 33 fields of `WorkOrderForm` are listed in `TABS`. `#order-costs` and `#chatter` each appear once and keep their ids.
4. **Steps and due note: no problem found.** All 14 codes other than 8 map to one step, as in the spec table. `due_note` uses the same boundary as `overdue()`, including 00:00 today and status 2.
5. **Accessibility and CSP:** no inline style or script. Tabs, menu and steps have text as well as colour. See H1, L1 and L6.
6. **Tests:** the new ones can fail. `floor-guard` reported six removed assertions; each is an import or signature change, or an assertion replaced by an equivalent one, not a weakened check.

## Test coverage gaps

| Area | Test needed | Priority |
|---|---|---|
| `static/js/app.js:33` | e2e: `scrollY` is 0 on opening asset, plan and order pages | HIGH |
| `static/js/kanban.js` with tabs | e2e: tab counts after a move | MEDIUM |
| `TABS` in `detail_context.py` | unit: every `WorkOrderForm` field is listed in `TABS`; today only `name` is tested | MEDIUM |

## Set aside

- Phones show no overdue text for status 2 orders in the "Quá hạn" tab: the spec keeps `workorders/row.html` as it was.
- "Theo ngày" (tab) and "Công việc hàng ngày" (chip, export log) are the same preset: the spec fixes both labels.
- The second line of the name cell shows the full asset path, including parents above the user's Site root: the order page and asset picker already show it.
- Visual quality was not judged. The host screenshots I opened still show the old design.

## Scoring

| Criterion | Score | Evidence |
|---|---|---|
| Correctness (25%) | 7 | H1 affects two page types; M1 |
| Security (25%) | 9.5 | Scope and permission paths unchanged; CSP kept |
| Maintainability (20%) | 9 | Small modules, declarations checked at startup; L2 to L4 |
| Performance (15%) | 9 | One count query; `list-timing-261228.md` reports at most 29 ms slower |
| Tests (10%) | 8.5 | Strong unit tests; gaps above |
| Style (5%) | 9 | Consistent |
| **Total** | **8.6** | **PASS** |

## Before commit

1. Fix H1 and add its test.
2. Re-run the unit and e2e suites on the final tree.
3. Fix or accept M1 and M2.

## Unresolved questions

1. Did the 1702 and 89 passes include the 14:18 edits?
2. Should "Lưu vật tư" stay primary (L1)?

---

# Soát lại (2026-12-28, 14:41)

**Score 9.2/10. PASS. Critical: 0. High: 0. Medium: 0. Low: 3 open (2 new, 1 left alone on purpose).**

Read only; no test, container or browser was run. Covers only edits made after the first report. The range now has 69 changed paths: the first 65 plus `static/js/kanban.js`, `tests/e2e/test_asset_flow.py`, `tests/catalogs/test_catalog_screens.py` and the generated `docs/project-structure-map.md`. Total: 69 reviewed + 0 skipped.

## Earlier findings

| Finding | Status | Evidence |
|---|---|---|
| H1 | Fixed | `app.js` sets `scrollLeft` on the strip only. `test_asset_flow.py:101` checks `scrollY == 0` at both widths, on the page where the tabs sit below the first screen, so it would catch the old code |
| M1 | Fixed | `kanban.js:45,50-57` re-reads the current URL, so counts keep the filters and Site scope. The new e2e checks a 0 to 1 change. See N1, N2 |
| M2 | Fixed | `docs/user-guide.md:20` covers both button forms |
| L1 | Open, left alone | Predates this work. Accepted as out of scope |
| L2 | Fixed | `is_filtered` removed; no caller remains |
| L3 | Fixed | Only the bold, tabular `dd` rule remains (`order-form.css:72-75`) |
| L4 | Fixed | The eleven icons are gone and nothing refers to them |
| L5 | Fixed | `docs/design-guidelines.md:83` says "menu ngang" |
| L6 | Fixed | Plain `content` fallback at `app.css:151` |
| L7 | Fixed | Rules limited to `.order-layout`; read-only tables elsewhere are untouched |

## New findings

- **N1 (Low). The total above the board disagrees with the tab after a move.** `static/js/kanban.js:50-57`, `templates/core/lists/kanban.html:2`. On `?view=kanban&preset=unfinished`, closing one of 12 orders changes the tab to 11 while the line above the board still says "12 phiếu". That line was already stale before this work; the refreshed tab now makes it visible. Fix: also replace `.list-count` from the fetched page.
- **N2 (Low). Two quick moves can leave an old count.** `static/js/kanban.js:50-57`. Each move starts its own fetch. If the first response arrives last, it overwrites the newer numbers until the next move or reload. Fix: keep a request number and ignore any response that is not the latest, as `selects.js` already does.

## Other changes checked, no problem found

- Breadcrumb order code: `.crumb li.crumb-code` ties with `.crumb li:last-child` on specificity and comes later, so the code is not truncated.
- Hidden `h2` on the order page restores the h1, h2, h3 order.
- Tom Select height and `scroll-padding-bottom` apply only to touch or narrow screens; the padding also needs `.order-actions` on the page.
- `test_catalog_screens.py` still requires exactly one current item in the menu. This follows the new breadcrumb mark; it does not weaken the check.

## Test gaps still open

- MEDIUM: no test requires every `WorkOrderForm` field to be listed in `TABS` (`apps/workorders/detail_context.py:28`). All are listed today.

## Scoring

| Criterion | Before | Now | Evidence |
|---|---|---|---|
| Correctness (25%) | 7 | 9 | H1 and M1 fixed; N1, N2 are minor |
| Security (25%) | 9.5 | 9.5 | Refresh uses the normal list view, so scope and permissions apply |
| Maintainability (20%) | 9 | 9.5 | Dead code, CSS and icons removed |
| Performance (15%) | 9 | 9 | Each move reloads the full board page once; acceptable for a manual action |
| Tests (10%) | 8.5 | 9 | Both new e2e checks target the reported failures |
| Style (5%) | 9 | 9 | Consistent |
| **Total** | **8.6** | **9.2** | **PASS** |

## Condition

The final full `check.sh` run was still in progress when this was written. Commit only after it passes: the last unit run had one failure, and its fix has not yet been confirmed by a full run.
