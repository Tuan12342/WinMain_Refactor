# Review: Kho (tồn kho từ báo cáo ERP)

Range: working tree against `38b09d9`, narrowed to the assigned paths. All inputs below are invented.

**Đã xử lý sau review (2026-12-25):** H1, M1–M4, L1–L3 đều đã sửa. Số dòng nêu dưới đây là của bản trước khi sửa.

**Score: 8.0/10, PASS. 0 critical, 1 high, 4 medium, 3 low.** Fix H1 before the first live import: a wrong link cannot be undone in the web UI.

## High

**H1. The old-code pattern swallows words, so items get a wrong code or are merged into one part.**
`apps/inventory/report.py:24` (used at `:42-49`, `apps/inventory/services.py:66-72`)

`(?:\s*[0-9A-Z]){5,14}` with IGNORECASE accepts any letters and spaces after "CT". Observed:

| Name in report | Code read | Effect |
|---|---|---|
| `Truc bom (CT CHINH)` and `Banh rang (CT CHINH)` | `CTCHINH` for both | One new part "Truc bom" holds the stock of both items |
| `Vong bi (CT09404031 SKF)` | `CT09404031SKF` | Existing part CT09404031 not matched, duplicate created |
| `Vong bi (CT09404031 thep` (lost bracket) | `CT09404031THEP` | Same |
| `Bulong (CT09404031-1)`, `(CT09404031/A)` | none | Part created under the ERP code |

Nothing warns the user: the preview shows only counts. The ERP link then wins on every later import, nobody has change permission on stock rows, and PROTECT stops deletion of the wrong part.
Fix: match the real code shape (for example `CT(?:\s*\d){8}` if every code is CT plus 8 digits; check against the catalogue first). List the new parts (ERP code, code read, name) in the preview.

## Medium

**M1. A report dated in the future blocks all later imports.** `apps/inventory/services.py:84-91`, `apps/inventory/report.py:101-113`
Input: `Report Date: 22-DEC-2062 08:48`. It imports; the next report, `23-DEC-2026 07:00`, is refused as "cũ hơn". There is no screen to remove the bad import, so it needs a DB fix. Fix: refuse a date later than now plus a small margin (one day).

**M2. The same warehouse code in two organisations mixes their stock.** `apps/inventory/models.py:40`, `apps/inventory/services.py:73, 119-124`
Input: T01 has warehouse `STAGE` with items 1.1.1 = 5 and 1.1.2 = 7; then import T02 with `STAGE`, item 1.1.1 = 1. Result: the warehouse moves to T02, T01's 1.1.1 is overwritten with 1, and T01's 1.1.2 = 7 shows as T02 stock. `emptied` is worked out before the warehouse moves, so it misses that row. Not reachable while every code carries its organisation prefix (`T01.…`). Fix: refuse a report whose warehouse code belongs to another organisation, or make (organization, code) unique.

**M3. ERP unit "M" can become "Mét vuông".** `apps/inventory/services.py:146-162`
Units are matched on their first three letters, and the most used one wins. Input: web units "Mét" (0 parts) and "Mét vuông" (1 part), report unit `M`. Result: stock shown in "Mét vuông". "Cuộn" and "Cuốn" collide the same way (`CUO`). Fix: prefer a unit whose whole unaccented name equals the code (`MET`), then fall back to three letters; show the unit mapping in the preview.

**M4. A wrapped name split by a page break probably refuses the whole report.** `apps/inventory/report.py:83-85, 90-93`
Input: item row at the end of page 1, its continuation line after the page 2 header. `Subinventory:` resets `last`, giving "Dòng 17 không đúng mẫu báo cáo". It fails loudly, with no wrong data, but the user cannot get past it. Unconfirmed: whether the ERP ever breaks a page there. Fix: reset `last` only when the warehouse changes.

## Low

**L1. Odd values pass the preview, then give a 500 on confirm** (rolled back, no data lost). `apps/inventory/report.py:83-85, 101-120`
Observed `DataError` for: warehouse code of 33 characters, organisation of 17, warehouse name of 256, quantity `123456789012345,000`, date `01-JAN-0001`. Fix: check these limits in `read_report` and raise `ReportProblem`.

**L2. "Số vật tư" counts stock rows, not parts.** `apps/inventory/services.py:115`, `apps/inventory/views.py:59`, `templates/inventory/import.html:47`
Input: one item in two warehouses. The message says "Đã nạp tồn của 2 vật tư". Use "dòng tồn", as the confirm button does. The "Hết tồn" column has the same problem.

**L3. New units are created without being announced.** `apps/inventory/services.py:158-162`
Input: report unit `XYZ`. A unit named "XYZ" is added; the preview and result message mention only parts.

## Checked, no defect found

- Deleting a part or unit that has stock: `apps/core/crud/views.py:173` catches `ProtectedError` and shows a message (read, not run).
- Regex backtracking: worst hostile input of 100k to 200k characters took 9 ms. 22,000 continuation lines on one item took 0.6 s.
- Double submit and concurrent imports: one-use token plus advisory lock, all in one transaction (read; only the double submit has a test).
- Speed with 28,000 parts and 6,750 rows: preview plan 0.75 s, first save with 2,850 new parts 3.2 s, second save 1.9 s, list search 0.15 s. Gunicorn's timeout is 120 s.
- Permissions: only admin imports; the import page returns 403 to others.
- User guide: matches the behaviour, apart from the wording in L2.

## Behaviour changes

- Parts and units with stock rows can no longer be deleted, even at quantity 0 (`apps/inventory/models.py:66-72`).
- The part catalogue now also grows through stock imports (`apps/inventory/services.py:102-110`).

## Evidence

- Full non-e2e suite: 1700 passed. Ruff check and format clean, mypy clean on `apps/inventory`.
- The 24 probe cases ran from a scratch folder against the pytest test database.
- Not run: `tests/e2e/test_stock_flow.py` (read only), and the real report.
- Floor guard flags `# type: ignore[arg-type]` at `apps/inventory/views.py:54`. Acceptable: the view already requires a permission, so the user is never anonymous.
- File coverage: 24 changed = 24 reviewed + 0 skipped. Outside the scope as instructed: `compose.override.yaml`, `plans/`.
- `mark-evidence.cjs` not run: this feature has no phase file, and it would change workflow gates.

## Test coverage gaps

| Case | Priority |
|---|---|
| Text in brackets that is not a code, or a code followed by words (H1) | HIGH |
| Future date (M1), same warehouse code in two organisations (M2) | MEDIUM |
| Unit mapping with "Mét" and "Mét vuông" (M3), page break inside a name (M4) | MEDIUM |
| Over-length values (L1) | LOW |

## Scoring

| Criterion | Score | Evidence |
|---|---|---|
| Correctness | 6.5 | H1, M1 to M4 |
| Security | 9 | Permission, CSRF, one-use token; only L1 |
| Maintainability | 8.5 | Small files, clear split |
| Performance | 8.5 | Timings above |
| Test coverage | 7.5 | Main paths covered, gaps above |
| Code style | 9 | Lint clean, follows the project |
| **Weighted** | **8.0** | **PASS** |

## Unresolved questions

1. Do all web codes have the form CT plus 8 digits? This decides the H1 pattern.
2. Can two ERP organisations use the same subinventory code? If not, M2 needs only a guard.
