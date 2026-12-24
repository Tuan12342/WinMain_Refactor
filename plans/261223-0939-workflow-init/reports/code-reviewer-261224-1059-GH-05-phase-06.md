# Code review: phase 6 "Yêu cầu sửa chữa"

Date 2026-12-24, branch `feat/phase-05-asset-screens`, uncommitted tree against `e17e5f5`.

## Verdict
**7.4/10, 0 Critical, 1 High, 1 Medium, 4 Low.** Above the 7.0 pass bar, but fix H1 before merging: the lowest role can break the request list for a whole Site, and only SQL repairs it.

## Scope
- Range: working tree including untracked files.
- File coverage: 76 changed = 57 reviewed + 19 skipped.
- Reviewed: all 27 modified files under `apps`, `config`, `docs`, `static`, `templates`, `tests`; 28 untracked files (app, migrations, templates, tests, tester report); `phase-06-repair-requests.md`; `reference-rules.md`.
- Skipped: 18 modified files under `plans/` (other phase files, generated status and report files) and `plans/reports/branches/feat__phase-05-asset-screens/commit-latest.md`. No source file skipped.
- Probes: 2 short pytest runs with a temporary test file, now deleted. The full suite, linters and e2e were not rerun; see the tester report.

## Findings

### H1 (High). A date in year 1 is saved, then every page that reads the row returns 500
`apps/core/forms.py:67` (`moment_input`), reached from `apps/repair_requests/forms.py:45` and `:86`

The tester's L2 is worse than reported. "Gửi yêu cầu" returns 500 and rolls back only because `lock_request` rereads the row. "Lưu nháp" and the detail page do not reread it, so the value is committed. PostgreSQL stores it as 1 BC and psycopg cannot load it.

Reproduced:
1. A guest posts the send form with `arising_at=0001-01-01T00:00` and `action=save`: 302, row stored.
2. For another user of the Site, the request list, its Excel export, the asset History tab and that request's page all return 500 (`timestamp too small (before year 1)`). The chart and other requests' pages still work.
3. `downtime_from` on the detail page does the same, posted by a production staff user.

Nobody can open the record to correct it, so recovery needs SQL. The work order list fails the same way when `planned_start` holds such a value (set directly in the DB; the form was not tried). That part predates this phase.

Fix once in the shared form, which also covers CSV import:
```python
# AuditedModelForm.__init__
EARLIEST = datetime(1900, 1, 1, tzinfo=UTC)
for field in self.fields.values():
    if isinstance(field, forms.DateTimeField):
        field.validators.append(MinValueValidator(EARLIEST, "Ngày phải từ năm 1900."))
```
Add `min="1900-01-01T00:00"` in `moment_input`. Test save-as-draft, detail save, and that the list still opens.

### M1 (Medium). Status e-mail goes to people who can no longer see the request
`apps/repair_requests/notifications.py:18-22`

`recipients` checks only `active`. Reproduced: the detector belongs to Site A, the machine is relocated to Site B, a Site B user cancels the request. The detector sees 0 requests but receives an e-mail with the full Site B asset path, the name and the description. The detector is added automatically, so nobody chose to send it. The work order version already checks this for the approver (`apps/workorders/notifications.py:42`), but not for its assignee or chosen recipients.

Fix: for a person with a linked account, require `visible_assets(person.user).filter(pk=req.asset_id).exists()`. Keep people without an account, since there is no Site to check. Decide whether the work order assignee and recipients follow the same rule.

### L1 (Low). Crafted upload returns 500
`apps/repair_requests/forms.py:38-39`

A file plus `attachments-clear=on` makes Django pass its `FILE_INPUT_CONTRADICTION` object, and the loop raises `TypeError: 'object' object is not iterable`. Reproduced; the page never sends this itself. Fix: base `FilesInput` on `forms.FileInput`, which has no clear box (confirm that two photos still arrive).

### L2 (Low). A failed multi-file send leaves files on disk
`apps/repair_requests/views.py:62-70`

The comment says a broken transaction leaves nothing behind. Reproduced: when the second attachment fails, the request is rolled back (0 rows) but the first file stays in `media`. Fix: collect saved names and call `delete_files` on any exception, or correct the comment and accept it.

### L3 (Low). Sender cannot see the resolver's notes after taking a request back
`apps/repair_requests/detail_context.py:47-48`

The comment says the section holds only empty fields in a draft. That is false after "Trở về nháp": guidance and assignee are kept but hidden from the sender, who may be revising because of them. Reproduced. Fix: also show the section when any field in `RESOLVER_FIELDS` has a value.

### L4 (Low). Mail failures now write record names to the server log
`apps/workorders/notifications.py:62`

`deliver` logs the subject, which contains the work order or request name. Before this change only the order code was logged. Fix: log a type and id passed by the caller. The callers already log the code or id as a warning.

## Behaviour changes
- Attaching a file (assets, orders, requests): before, no lock; after, the record row is locked and its state and Site are checked again (`apps/core/chatter/views.py:98-102`).
- Saving a stale asset or request page: before, a field the page never showed could be read as blank; after, it keeps the stored value (`apps/core/stale.py:42-45`). Work orders already dropped such fields through `shown`.
- Closing, cancelling or reopening a work order also updates its request, adds a log row and may send a second e-mail (`apps/workorders/transitions.py:95`, `:101`).
- Deleting an asset is refused when a request mentions it (`apps/assets/services.py:185`).
- Asset, work order, import and request create forms: all submit buttons are disabled after submit, one tick later, so the button name is sent (`static/js/app.js:33-39`).
- After a line table is swapped, focus moves only if it was lost or HTMX had restored it (`static/js/line-focus.js:14-16`).

## Checked, no defect found
- **Spec:** state table, field locks and copy table match FR-020 to FR-024 and the phase file.
- **Lock order:** tree, order, request, counter holds on every path read. The attachment view locks one row and takes no tree lock, so I see no cycle.
- **Tester bugs 1 and 3:** both fixes are correct and have tests.
- **Site isolation:** lists, export, history tab, links both ways, hidden related assets and log redaction. E-mail is the exception (M1).
- **Permissions:** resolver fields, actions, parts and attachments are enforced on the server.
- **Refactors:** `RelatedAssetsMixin`, `check_date_pairs`, `log_related` and `redact_log` keep work order behaviour.
- **Migrations:** one nullable one-to-one column plus new tables; no data rewrite.
- **CSP:** no inline script or style in the new templates.
- **floor-guard:** 4 new `type: ignore` comments, all for Django typing limits already ignored the same way elsewhere. Acceptable.

## Test coverage gaps
| File | Missing test | Priority |
|---|---|---|
| `apps/core/forms.py` | Year-1 date refused; list still opens (H1) | HIGH |
| `apps/repair_requests/notifications.py` | Recipient outside the Site (M1) | MEDIUM |
| `apps/repair_requests/forms.py` | File plus clear flag (L1) | LOW |

Otherwise strong: full state matrix, two-connection races, forged posts. `test_pages.py` (350 lines) and `test_races_and_guards.py` (376) exceed the 200-line guideline.

## Score
| Criterion | Score | Evidence |
|---|---|---|
| Correctness | 6.5 | H1; the main flow and sync are right |
| Security | 6 | H1 is a lasting outage any role can cause; M1 leaks across Sites |
| Maintainability | 8.5 | Small modules, one place per rule |
| Performance | 8.5 | Related rows preloaded; no N+1 seen |
| Test coverage | 8.5 | Races and guards covered; gaps above |
| Code style | 9 | Consistent with the project |
| **Weighted** | **7.4** | **PASS, fix H1 before merge** |

## Set aside
- The intended decisions listed in the review request.
- Email sent inside the web request: existing work order pattern.
- Relocation between form validation and `create_request`, which checks only that the asset exists: tiny window, same as work order creation.

## Unresolved questions
1. M1: should work order assignees and chosen recipients also be filtered by Site?
2. The intermittent e2e failure in the asset parts table (tester report) was not investigated here.
