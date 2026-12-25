# Tester: phase 11 legacy import (2026-12-25)

## Result
- `tests/legacy`: **61 passed, 0 failed** (`-n 2`). 23 new cases. ruff check, ruff format, mypy clean.
- Full suite not rerun (per task). Coverage % not measured.
- **Phase not ready**: bugs below reproduced, left out of suite. Probe file deleted.

## Added
- `tests/legacy/exports_full.py`: rows for every mapped table.
- `test_every_table.py`: all tables load, reconcile, rerun stable; child to parent links; 3 rule part tables with same id.
- `test_messages.py`: HTML variants, subject-only notification, email/comment text, unknown author, follower without user, edited message on rerun.
- `test_people_and_trees.py`: duplicate employee-user, adopt native user (plain/superuser), duplicate site names, unreadable category parent, rerun after rows changed.
- `test_files.py`: order image, plan image, `ir.attachment`, shared document, no extra files on rerun, files removed when import fails midway.

## Bugs
Base for repro: `rows = exports_full.full()`, then `load(exports.write(tmp_path / "e", rows))`. Each crash aborts the whole import (rolled back).

| # | Sev | Change to `rows` | Result |
|---|---|---|---|
| 1 | High | `rows["cmms.downtime.history"][0]["downtime_to"] = "2025-01-01 00:00:00"` (from is 2025-02-01) | `CheckViolation downtime_end_after_start`. Spec step 4 says end-before-start must load and be listed. `DowntimeHistory` has no entry in `record_rules.RULES` |
| 2 | High | same row, `["downtime_to"] = False` | `NotNullViolation downtime_to` |
| 3 | High | `rows["cmms.downtime.history"].append(rows["cmms.downtime.history"][0] \| {"id": 2})` | `UniqueViolation ..._work_order_id_key` (new model: one row per order). Old site keeps the row on reopen (KB-02); whether it also creates a second one is unverified |
| 4 | Medium | `rows["cmms.unusual.breakdown"][0]["arising_date"] = False` | `NotNullViolation arising_at` |
| 5 | Medium | `rows["cmms.asset.event"][0]["date_submitted"] = False` | `NotNullViolation occurred_at` |
| 6 | Medium | `rows["cmms.meter.reading.history"][0]["date_read"] = False` | `NotNullViolation read_at` |
| 7 | Low | Before first import: `Employee.objects.create(name="x", user=User.objects.create_user("an.tv"))` | adopted user already linked: `UniqueViolation accounts_employee_user_id_key` |
| 8 | Low | Import with employee 51 holding user 40; then move it to employee 50 and import again | same `UniqueViolation` |
| 9 | Low | Add site 7 "Cà Mau", import; swap names of sites 5 and 7, import again | `UniqueViolation assets_site_name_key` |
| 10 | Low | Import; `rows["mail.followers"] = []`; import again; reconcile | stale follower kept, reconcile fails "1 mục lệch" |

Whether real data triggers 1-6 is unknown; a `--dry-run` on the real export stops at the first one.

## Success criteria
- Covered by synthetic tests: write methods blocked, rerun counts, refuse native orders, no rule triggering, timestamps, category roots, status 9, next code above old.
- Not testable here: old-site counts before/after export, 100% match on real data, `git status` after real run (`/export/` is ignored), user sign-off.

## Note (read from code, not tested)
- `ProjectRules` maps a project to the last site when two sites share a name, with no issue listed.

## Unresolved
- Downtime with several rows per order: which one to keep, others void or dropped?
- Empty required dates: fall back to `create_date`, or skip and list?
