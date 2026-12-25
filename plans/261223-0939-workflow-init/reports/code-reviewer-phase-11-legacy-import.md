# Code review: phase 11, legacy data migration (2026-12-25)

**Score 7.75/10. PASS for merge (bar 7.0), 0 critical, 3 high, 6 medium, 8 low.**
**Do not run the real export or the cutover before H1-H3 and M1 are fixed.** They let data go missing, or work orders appear, while every report says "OK".

Labels: **[Ran]** reproduced with a throwaway test in a `--rm` container; **[Read]** follows from the code; **[Unverified]** depends on old-site behaviour not in the repo.

## Scope
- Range: working tree vs HEAD `9686e9e`, untracked included. `plans/**` and `compose.override.yaml` excluded as asked.
- Files: 57 changed = 52 reviewed + 5 skipped. Skipped: `tests/legacy/{exports_full,test_every_table,test_files,test_messages,test_people_and_trees}.py`, added by the tester during this review. No source file skipped.
- Also read: planning generation, triggers, milestones, schedule, follow_ups, builder; meters services; chatter files and redaction; old-site field dictionary and lab results.
- Not run: full suite, lint, mypy, exporter. Old site not contacted.

## High

### H1. The exporter can stop early and still report "không đổi" [Ran; trigger Unverified]
`scripts/legacy_export/exporter.py:80-82`, `scripts/legacy_export/__main__.py:44-49`, `apps/legacy/reconcile.py:31-34`
- `search` returning an empty page ends the table. OpenERP 7 applies `LIMIT` first and removes unreadable rows afterwards for `mail.message` (and `ir.attachment`) for any user except uid 1. The survey shows the exporting admin is uid 45 and cannot see two Sites. This OpenERP behaviour is from memory of its 7.0 source, not from the repo.
- Scenario: 200 consecutive messages belong to hidden or deleted records (for example a bulk asset import). The page is empty, and all later messages are lost.
- Nothing notices. `counts_before` is only compared with `counts_after`; the importer and reconcile compare the manifest with the file it was made from. Simulated with 6 readable rows: before 6, after 6, exported 2, run finished normally.
- Fix: fetch all ids once without a limit (`export_files` already does), then read in pages. At the end of each table fail if `len(ids) != counts_before[model]`. Make reconcile check `counts_before` too. This also catches any other cause of missing rows.

### H2. The pre-launch safety check always prints "0 phiếu sắp sinh" [Ran]
`apps/planning/scheduler.py:33-34`, `docs/deployment-guide.md` section 8 step 3.2, spec step 7
- `pending()` returns `[]` while `generation_enabled` is off. The import always turns it off, and the guide says to run the dry run before turning it on.
- Same imported DB: off gives 0 orders, on gives 1.
- Scenario: the admin sees 0, turns generation on, and within 10 minutes the scheduler creates one order for every overdue unlimited rule.
- Fix: let the dry run ignore the switch and say so ("Công tắc đang tắt; nếu bật sẽ sinh N phiếu"). Test it with the switch off. Also list the active meter rules, which spec step 7 requires and no command prints.

### H3. Exported data is dropped with no trace [Ran]
`scripts/legacy_export/exporter.py:61,129-142`, `apps/legacy/files.py:26-31,156-160`, `apps/legacy/tables_*.py`

Exported, never imported, never reported:

| Table | Columns |
|---|---|
| `cmms.scheduled.maintenance` | `maintenance_type`, `bom_ids` |
| `cmms.meter.reading` | `notes` |
| `cmms.unusual.breakdown` | `phase_arising_id` |
| `cmms.task`, `cmms.project` | `document_ids` |
| `cmms.task.group` | `asset_ids` |
| `cmms.document` | `note` |
| `cmms.work.order.log` | whole table (0 rows at survey time) |
| `cmms.schedule.trigger` | `is_generated` |
| `cmms.general.setting` | `sent_mail` |
| `mail.message`, `product.uom`, `res.partner` | `attachment_ids`; `symbol`; `supplier`, `customer`, `is_company` |

- With meter notes, plan type, plan BOM, phase and a log row filled in: `import-issues.csv` was empty and reconcile said 134/134.
- `maintenance_type` changes behaviour: `builder.py` always creates orders as type 1 (Định kỳ), whatever the old plan said.
- The safety nets are not connected. `not_exported()` skips every exported column, so these can never appear in it. Its result is written to the manifest and nothing reads or prints it. `Files.unattached()` is never called, so documents linked only to tasks, projects or nothing vanish.
- `CHECK_UNMAPPED` leaves out the three rule tables, so their `estimate_labor` is not counted either.
- Fix: declare each table's deliberately dropped columns, count the non-empty values, and print them in `reconcile-report.md` with `not_exported` and `unattached()`. Add a test that every exported column is mapped, used by a rule, or declared dropped. Then the user decides on plan type and meter notes.

## Medium

### M1. Files lost in the copy pass reconciliation [Ran]
`apps/legacy/files.py:70-72,84-87`, `apps/legacy/reconcile_chatter.py:71-92`
A missing file means "no image" to both commands. With a manifest claiming 9 asset images and none on disk, reconcile passed. An interrupted copy of `export/full` to the server loses images silently, and the guide then deletes `export/`. Missing documents are listed in the CSV, but reconcile still passes.
Fix: in `open_source`, compare the file count of each `files/<key>` with `manifest["files"][key]["count"]` and refuse on mismatch.

### M2. Reconcile shares the importer's mapping, and "Khớp" hides dropped links [Ran]
`apps/legacy/reconcile.py:52-60`, `apps/legacy/context.py:91-109`, `reconcile_legacy.py:39-57`
- Expected values come from the same `prepare()`, tables and rules. A wrong source column, a wrong `Choice` default, a wrong time zone or a wrong `next_due` matches itself. Only order status, child counts, two cost totals, the counter and tree structure are independent.
- An asset whose supplier is unreadable loses the link and still reports 134/134. The report shows one total per kind, not which column.
- Spec step 8 asks for the number of non-empty links per foreign key. It is missing.
- Fix: for each `Link`, count non-`False` raw values and non-null DB values, and show both with the difference. Hand-check about 20 records against old-site screens, including both rule types.

### M3. Meter rules with threshold 0, or with an unclear type, stay on without a warning [Ran]
`apps/legacy/plan_rules.py:29-31,110-113`
OpenERP returns `0.0` for an empty float, so `threshold is not None` is always true. A "greater than 0" rule was imported active, with no issue, and fires on any positive reading. Rules marked both or neither type are treated as "when" silently; the survey has one of each. Whether a real "> 0" rule exists is unverified.
Fix: treat threshold 0 as incomplete (off and listed), and list rules with both or neither type.

### M4. Running the import again overwrites users' work [Ran]
`apps/legacy/importer.py:42-61`
The guard only counts records without `legacy_id`. An edited imported order (status and completion note changed) was reset to the old values with no warning. Scenario: after opening, users close some of the 504 waiting orders but create nothing new; someone reruns the import.
Fix: refuse when any imported row changed since the import (`updated_at` later than the old `write_date`), or require an explicit `--overwrite` once legacy rows exist.

### M5. Importing a newer export breaks the tree when an asset was deleted on the old site [Ran]
`apps/legacy/trees.py:81-83`
`clear_paths()` renames every path, but only assets in the export get a new one. The deleted asset kept path `~5` at depth 2. Reconcile reports a tree error but not the cause; other stale rows are not reported at all, because `by_legacy_id` filters to exported ids. The empty production DB is safe; the acceptance DB is not.
Fix: refuse, listing the ids, when the DB holds legacy rows that the export lacks.

### M6. Downtime rows and empty required dates abort the import [Ran for duplicates; rest from the tester]
`apps/legacy/record_rules.py:134-140`, `apps/legacy/tables_order.py:159-171`
Two downtime rows for one order raise `IntegrityError`. The tester also reproduced end before start, an empty end, and empty event, request and reading dates. Nothing is lost, but the spec says such rows must load and be listed. The survey counted 0 downtime rows, so this is not high.
Also check `is_void`: an old row on a reopened order is imported as valid (KB-02).
Fix: add a downtime rule class. For empty required dates use `create_date` and list them.

## Low
- **L1 [Ran]** `import_legacy` accepts a `--trial` export (50 rows per table) without a warning, and reconcile passes. Refuse unless `--allow-trial`.
- **L2 [Ran]** `messages.py:83-90,118`: a second "Tài Sản" change in one message becomes "Tài Sản (2)", gets field `legacy`, and skips cross-Site redaction. Look up `FIELDS` before numbering. "Tài Sản Cha" is not redacted either.
- **L3 [Ran]** A rule not yet started (`nextcall == start_on`) generates at once: a start of 01-06-2027 is due now. `is_generated` is ignored. List such rules before switch-on.
- **L4 [Ran]** A Site created by hand with an old Site's name aborts the import, yet guide section 2 step 5 says to create Sites and users first. Tell the reader to skip that step before a migration.
- **L5 [Ran]** A meter never read gets `last_value = 0` instead of empty, so its first reading shows a false difference. Use empty when `date_submitted` is empty.
- **L6 [Read]** `people.py:46-59`: an old login equal to a native superuser's name takes over that account and it stays superuser. It is listed only as "Trùng tên đăng nhập". Refuse, or name the superuser case clearly.
- **L7 [Read]** The exporter does not record which old-site account is logged in. Resuming under a weaker account gives fewer rows. Store the uid in the manifest and refuse a different one.
- **L8 [Read]** `.gitleaks.toml`: `(^|/)export/` exempts any folder named `export`. Limit it to the root folder if the scan paths allow.

## Behaviour changes
- `MeterRule` DB constraint: an inactive rule may now be incomplete; before, never (`apps/planning/rule_models.py:225`). Turning it on still needs full conditions.
- `User`, `Comment`, `ChangeLog`, `Attachment` gain a nullable `legacy_id`; existing rows are unaffected.
- `import_legacy` always turns generation off (`apps/legacy/importer.py:84-87`).

## Checked, no problem found
- **Writes to the old site:** `call` is the only route to the page and blocks before sending. The allowlist holds five read methods. Resume drops a half-written line and re-reads it.
- **Time rules already generated:** `next_due` and `last_scheduled_for` give no duplicate for fixed weekly rules (240 of 248 surveyed), including expired ones. Meter "every" rules restart from the right milestone. An open imported order blocks a second one from the same meter rule.
- **Rollback:** one transaction, dry run included; written files are removed on failure.
- **Security:** message HTML becomes plain text and is escaped on display. Documents pass the normal upload checks, images are redrawn. Group ids match the survey's group list. The reconcile report holds only ids, counts and column names; `import-issues.csv` holds raw values and stays in the ignored `/export/`.
- **Django:** upserts key on real unique constraints, timestamps are restored after insert, and migrations match the models.

## Test coverage gaps
| Area | Priority |
|---|---|
| Exported count vs `counts_before`, empty page in the middle (H1) | HIGH |
| `run_scheduler --once --dry-run` with the switch off (H2) | HIGH |
| Every exported column mapped or declared dropped (H3) | HIGH |
| Missing files, threshold 0, rerun after user edits, asset missing from a newer export (M1, M3-M5) | MEDIUM |

## Scoring
| Criterion | Score | Evidence |
|---|---:|---|
| Correctness (25%) | 6.0 | H1-H3: loss or surprise orders with a clean report |
| Security (25%) | 8.5 | Read-only gate holds; L2, L6 |
| Maintainability (20%) | 8.5 | Declarative tables, small files; some unused safety code |
| Performance (15%) | 8.5 | Bulk upserts, tree built in memory |
| Test coverage (10%) | 7.0 | Good dirty-data tests; gaps above. Percentage not measured |
| Code style (5%) | 9.0 | Consistent with the repo |
| **Weighted** | **7.75** | **PASS** |

## Fix order
1. H1, M1: before the real export and copy.
2. H3, M2: before the user signs the reconcile report.
3. H2, M3: before generation is turned on.
4. M4-M6, then low items.

## Open questions
1. Do any plans use a type other than Định kỳ, and must that type be kept?
2. Must meter notes, the request's phase, and task or project documents be kept? The new tables have no field for the first two.
3. Did the survey's `mail.message` count (59,848, all models) come from the account that will run the export?
