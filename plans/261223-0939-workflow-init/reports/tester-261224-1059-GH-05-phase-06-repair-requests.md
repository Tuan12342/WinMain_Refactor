# Test report: phase 6 "Yêu cầu sửa chữa"

Date 2026-12-24, branch `feat/phase-05-asset-screens`, uncommitted tree.

## Verdict
Pass. No Critical/High/Medium defect found. 4 low items below. 1 e2e failure in the first full run, not reproduced, cause not established.

## Results
| Run | Result |
|---|---|
| Unit, before adding tests | 1148 passed |
| Unit, final | 1168 passed, 0 failed (130 PIL warnings) |
| E2E, run 1 | 54 passed, **1 failed**, 1 skipped |
| E2E, run 2 (final) | 55 passed, 0 failed, 1 skipped (mouse drag test, `test_work_order_form_flow.py:249`) |
| ruff check, ruff format, mypy (238 files) | clean |
| makemigrations --check | no changes |

Coverage percentages: not measured.

### E2E failure in run 1
`tests/e2e/test_asset_flow.py::test_edit_tabs_images_and_parts[mobile]`, line 117: after "Lưu vật tư" the SL cell still showed `2`, expected `5`, for 5 s.
- Alone: 8/8 passed. Full run 2: passed.
- Screen is the asset parts table (phase 5), not phase 6. The `line-focus.js` change in this diff only skips a focus call, so I see no path from it to the value; not proven.
- Treat as intermittent and watch it. Log: `C:\Users\BTC\AppData\Local\Temp\claude\s\025325355269\scratchpad\e2e-full-1.log`

## Acceptance criteria
| Criterion | Result |
|---|---|
| FR-020..FR-024 have passing tests | PASS |
| Production staff can send a request at 375px (with photos, no horizontal scroll) | PASS (`test_send_request_with_photo[mobile]`, run in Chromium, not a real phone) |

## Bugs (all Low)

**L1. File can be attached after the request is locked (race).** `apps/core/chatter/views.py:95`
`accepts_files` is checked on a row read without a lock.
Repro (two connections): A runs `create_work_order_from(req)` and has not committed; B posts `/chatter/repairrequest/<pk>/attach/`. Result: both succeed, 1 attachment on a `requested` request. Window is very small. The mechanism is in shared chatter code, so other records with `accepts_files` are probably affected too (not tested).

**L2. Date in year 1 gives HTTP 500.** `apps/repair_requests/services.py:51` path (`create_request`)
Repro: post the send form with `arising_at=0001-01-01T00:00` -> `psycopg.DataError: timestamp too small (before year 1)` (conversion from +07 to UTC). Only the send screen was tried; other datetime inputs not tested.

**L3. Deeply nested `original` field gives 500.** `apps/core/stale.py:35-36` and `:59-60`
Repro: POST `/repair-requests/<pk>/` with `original="[" * 100000` and no `version` -> `RecursionError` (only `ValueError` is caught). Crafted request by a signed-in editor only. Line 35 predates this diff; line 59 is the new copy.

**L4. Enter in a text box on the send screen sends the request.** `templates/repair_requests/create.html:14-15`
From reading the markup, not run: "Gửi yêu cầu" is the first submit button, so implicit submission uses it. The detail page deliberately makes Save the default. Confirm which is wanted.

## Probed, held up
- cancel vs back-to-draft, create order vs cancel (both orders), part line vs create order (both orders): one winner, nothing lost or duplicated.
- Save while the order is closing; edit while submit is in flight: no deadlock, no overwrite, message names the lost field.
- Lock order tree -> request; kanban move to Done closes the request.
- Forged `state`/`created_by`/`updated_by` ignored; foreign asset and retired employee refused on create and edit; sender cannot post `create_order`.
- Export, attachment download, chatter, history tab, CSV import respect Site scope. Request and order follow a relocated asset.
- Deleting UoM, part, priority, employee, error type used by a request: 409, row kept.
- 256-char name, NUL in text: form error (200). Bad line ids/sections: no 500.

## Mutation checks
All on application code, one at a time, restored after each. Final `diff -rq` of `apps`, `tests`, `templates` against the pre-mutation copy shows only the new test file.

| Mutation | Existing tests | With new tests |
|---|---|---|
| remove `select_for_update` in `lock_request` | **survived** | red (5) |
| remove `lock_asset_tree` in `create_work_order_from` | **survived** | red (1) |
| create view without `transaction.atomic` | **survived** | red (1) |
| `lock_request` ignores Site scope | **survived** | red (1) |
| history tab drops `visible_to` | survived | survived (redundant: asset page is already scoped and the list filters by that asset) |
| remove sync in `on_closed` / `on_leave_closed` | red (3 / 2) | |
| form ignores `is_locked` | red (7) | |
| each of the 9 `COPIED` entries; related assets not copied | red | |
| `linked_order` / `source_request` without `visible_to` | red / red | |
| remove `check_unlocked` for lines | red (1) | |
| anyone may take back to draft | red (3) | |
| `merge_stale` drops the unlocked-field fix | red (1) | |
| remove delete-asset guard; hidden related assets not kept | red / red | |

Why the first survived: `test_double_click_creates_one_work_order` is serialized by the asset tree lock, so it passes without any row lock.

## Tests added
`tests/repair_requests/test_races_and_guards.py` (new, 20 cases, 355 lines):
two-connection races (cancel/to-draft, create/cancel, part line/create, save/close, edit/submit, lock order), lock_request scope, kanban close, relocation, forged POSTs, add-without-change leaves nothing, cross-Site files/export/import.
Over the 200-line guideline; can be split into races and guards if wanted.

No application code changed. Temporary probe tests removed. Nothing committed.

## Notes
- During the run `docs/design-guidelines.md` and `docs/project-architecture.md` became modified, and `winmain-cmms-web-1`/`scheduler-1` show a restart. I did neither on purpose; presumably another session. Code under `apps`, `tests`, `templates` matched my backup.

## Recommendations
1. Decide L4; fix L2/L3 in the shared layer when convenient.
2. If the asset parts e2e fails again, save a screenshot/trace on failure to find the cause.

## Unresolved questions
- Any role with change permission (including Khách) can edit and send another person's draft or new request in the same Site. Intended? Spec does not say.
