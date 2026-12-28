# Code review: phase 1, legacy backlog and "Chờ tôi duyệt"

**Score 9.1/10. Critical: 0. High: 0. Medium: 2. Low: 3. Verdict: PASS.**

By reading only: no tests, builds or migrations were run, so this does not confirm that the suite passes.

## Scope

- Range: working tree against HEAD (bde1779), limited to `apps templates static tests docs` and `reference-rules.md`.
- Coverage: 29 changed = 29 reviewed + 0 skipped (25 tracked, 4 untracked). Other files under `plans/` were excluded as asked.

## Medium

### M1. After a rollback and re-deploy, orders handled in between stay marked as backlog
`apps/workorders/migrations/0008_mark_legacy_backlog.py:23`, `apps/workorders/tones.py:17` and `:35`

`scripts/rollback.sh` goes back to the old image and keeps the database. The old `transitions.apply` does not know `is_backlog`, so it never clears it. On the next deploy, 0008 is already recorded as applied and does not run again.

Scenario: deploy, roll back for a day, staff start legacy order A and close legacy order B, deploy again.
- A is in progress and late, but is missing from Quá hạn, Của tôi and Chưa hoàn thành until its next transition. This contradicts KB-12.
- B sits in "Đã hoàn thành" with a grey "Tồn từ web cũ" badge, because `tone` and `due_note` test only `is_backlog`, while `backlog()` also requires unfinished.

The deploy itself has no such window: `deploy.sh` stops web and scheduler before `migrate`.

Fix:
1. In `tone` and `due_note`, use `work_order.is_backlog and work_order.status.code not in FINISHED`, matching `backlog()`.
2. Write down a step for re-deploying after a rollback: clear `is_backlog` on orders that have a `ChangeLog` row with `field="status"` and `legacy_id IS NULL`. A later data migration can do the same.

### M2. After "Xem tất cả phiếu tôi được duyệt", every tab is silently limited to awaiting orders
`apps/core/lists/tabs.py:49` and `:75`

`awaiting_all` is not a tab, so `tabs_of` treats it as an "other" preset and carries it into every tab link and count. This is separate from the deliberate choice to keep presets such as `week`: here it is the wider preset itself that sticks.

Scenario: an approver clicks the link, then looks for old orders.
- "Tồn từ web cũ" shows 0 even when backlog orders exist, because `awaiting_all` contains `current()`. "Đã hoàn thành" also shows 0.
- "Tất cả" is highlighted with the reduced count, and clicking it reloads the same URL.
- The only ways out are the chip's x or "Xoá bộ lọc".

Fix: drop wider presets when switching tabs.

```python
def kept_presets(state, offered):
    replaced = offered.keys() | {tab.wider for tab in offered.values()}
    return [key for key in state.presets if key not in replaced]
```

Use it for `others` in both functions. In `tabs_of`, also avoid marking "Tất cả" as current while a wider preset is active. Test: open `preset=awaiting_all` and check that the backlog count is unchanged and the "Tất cả" URL has no `preset`.

## Low

### L1. The migration test does not protect the `field="status"` condition
`tests/workorders/test_backlog.py:116`

Every log row in the test has `field="status"`. If that condition were removed from 0008, the test would still pass, yet a legacy order where someone only edited the priority on the new site would no longer be marked.
Fix: add an open legacy order with a native log for `field="priority"` and expect it to be marked. A cancelled (8) order is also worth adding; only 7 is covered.

### L2. No test covers `& unfinished()` in `backlog()`
`tests/workorders/test_backlog.py:90`, `apps/workorders/statuses.py:49`

`test_closed_backlog_is_not_listed` closes the order through `apply`, which clears the flag, so it passes without `unfinished()`. That condition matters only in the M1 case.
Fix: also set `is_backlog=True` directly on a finished order, then expect tab count 0 and no backlog badge.

### L3. Section 4 of the rules no longer matches the code that cites it
`plans/261223-0939-workflow-init/reference-rules.md`, section 4

`presets.py` and `tones.py` name section 4 as their source, but it still defines Chưa hoàn thành, Quá hạn, Của tôi and the row colour order without backlog. KB-12 in section 5 is correct.
Fix: add one line to section 4: "Trừ phiếu tồn, xem KB-12."

## Behaviour changes (intended)

- Của tôi, Chưa hoàn thành, Quá hạn, Chờ tôi duyệt, and saved filters or pinned tiles using them: included legacy open orders, now exclude them (`apps/workorders/presets.py:44`).
- Chờ tôi duyệt: was every order the user may approve, now only those naming the user or nobody (`presets.py:48`).
- List, kanban, calendar, tiles and detail: legacy open orders lose the red, purple, green or blue tone and get a grey label (`tones.py:17`).
- Legacy import: now sets `is_backlog` from the old status (`apps/legacy/order_rules.py:40`).

## Checked, no defect found

- **Migration 0008:** `legacy_id=None` becomes `IS NULL`; imported logs always carry a `legacy_id`; `status` and its unique `code` are required, so the exclude has no null case. Django turns the joined update into a `pk IN` subquery. A legacy order closed and reopened on the new site has a native log and is not marked. On a fresh DB it updates nothing and the import sets the column. `updated_at` is untouched.
- **Status changes:** buttons and kanban both go through `transitions.apply`; I found no other code that changes the status of an existing order. The edit form saves an instance re-read under lock.
- **Readers of `unfinished()`:** order generation and report M2 are unchanged. Asset history uses `FINISHED` directly. Repair request sync does not read the flag.
- **Import and reconcile:** both use `prepare`, so the derived column is written and compared the same way. Reconcile is documented as a check to run before users start work.
- **Rollback inserts:** `db_default=False` lets the previous release add orders.
- **Scope:** presets only narrow `definition.queryset(user)`; `awaiting_all` still depends on the approval permissions.
- **Moved presets:** the seven old-site presets are unchanged; no import of the old location remains in the reviewed code.
- **floor-guard:** its two "assertion removed" hits are tab counts raised from 6 to 7 and from 7 to 8. Not a weakening.

## Set aside

- Editing a backlog order (new assignee or dates) without a transition leaves it out of the assignee's lists. The spec says only a status change returns it.
- `awaiting_all` excludes backlog orders waiting for approval. The spec says so.

## Test coverage gaps

| File | Needed | Priority |
|---|---|---|
| `apps/core/lists/tabs.py` | tab links and counts while `awaiting_all` is active (M2) | MED |
| `apps/workorders/tones.py`, `statuses.py` | flag left on a finished order (M1, L2) | MED |
| `apps/workorders/migrations/0008_mark_legacy_backlog.py` | native log for another field (L1) | LOW |

## Scoring

| Criterion | Score | Evidence |
|---|---|---|
| Correctness | 8.5 | Main paths correct; M1 needs a rollback, M2 misleads after one click |
| Security | 10 | No scope or permission widening |
| Maintainability | 9 | Small, clear split; L3 |
| Performance | 9.5 | Still one count query for all tabs; indexed log lookup in 0008 |
| Test coverage | 8 | Good behaviour tests; L1, L2, M2 not covered |
| Code style | 9 | Follows the project; new files stay under 200 lines |
| **Weighted** | **9.1** | **PASS** |

Type coverage, test coverage percentage and lint were not measured.

## Unresolved questions

None.
