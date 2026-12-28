# Review: ẩn mục Cấu hình

Range: working tree against `94d7872`, narrowed to `apps`, `tests` and the untracked `tests/core/test_config_menu.py`.
Coverage: 7 changed = 7 reviewed + 0 skipped. Also read `docs/user-guide.md` and the `reference-rules.md` diff.
By code reading only; no tests, build or app were run.

**Score: 8.6/10, PASS. 0 critical, 0 high, 1 medium, 3 low.**

## Medium

**M1. `task_create` without a maintenance role: the new menu links lead to 403.**
`apps/core/navigation.py:103-104`, `apps/core/crud/definition.py:62`, `apps/accounts/roles.py` (`task_create`)

`task_create` implies add, change, delete on tasks and task groups, but not view. View comes only from a maintenance role. The menu asks for `change`; `opens_for` also asks for `view`.
Failure: a user with "Tài sản / Khách" (or only "Quản trị hệ thống") plus `task_create` sees "Hướng dẫn công việc" and "Nhóm công việc", clicks, gets 403. Saving a new task also redirects to that 403. The list was already 403 for them before this change; the visible dead link is new. `docs/user-guide.md:80` promises this entry to everyone with the permission.
The user form and the legacy import both allow this combination. Not checked: whether any live account has it.
Fix, without touching `roles.py`:

```python
return (
    self.allows(user, "add")
    or self.allows(user, "change")
    or (self.allows(user, "view") and bool(user.has_perm(CATALOG_ADMIN)))
)
```

Add a test: `task_writer("asset_guest")` and `task_writer("admin")` get 200 on `/catalogs/tasks/` and `/catalogs/task-groups/`.

## Low

**L1. SC-4 is only partly tested.** `tests/core/test_config_menu.py:63`, `tests/catalogs/test_catalog_screens.py:110`
Opening and creating are covered; editing and deleting by a `task_create` user are not. The older test posts without following the redirect, so it passes although its user (no role) lands on 403. Fix: use `follow=True`, check 200, and add one edit and one delete.

**L2. The rewritten viewer test dropped the "no edit controls" check.** `tests/catalogs/test_catalog_screens.py:89`
Hidden add button and unlinked rows still matter for the admin on `work-order-statuses` and `maintenance-types`. If the `fields` guard were lost on the list, no test would fail. Fix: as admin, open `/catalogs/work-order-statuses/`; assert no `create_url` or `import_url` in the context and every `row.url` is None.

**L3. Dead condition.** `apps/assets/views.py:41,45`
The view now requires `assets.change_site`, so `can_change` is always true. Remove it.

## Behaviour changes (intended)

- View-only users: `/catalogs/`, `/catalogs/<slug>/` were 200, now 403 (`apps/core/crud/views.py:22,76`).
- Asset roles: `/assets/sites/` was 200, now 403 (`apps/assets/views.py:23`).
- Non-admin catalogue editors: no "Về Danh mục" link on the list (`apps/core/crud/views.py:93`).
- Admins also see "Danh mục tài sản" under Tài sản (`apps/core/navigation.py:123`).

## Checked, no problem found

- CSV import needs `add`; line panels need `change`; update and delete need their own permission. No list or export definition exposes the closed catalogues or Site.
- No role has add without change, or delete without change, on a catalogue or Site, so no role-based redirect or cancel link hits 403 (M1 is the exception, through an extra permission).
- Import chain `navigation -> crud.definition -> core.forms, lines.section -> lists.definition -> chatter.scoping -> accounts.roles`: nothing in it imports `navigation`. No cycle.
- E2E `open_menu_item("Danh mục")` uses `exact=True`, so "Danh mục tài sản" does not make it ambiguous.
- Lookup permissions are unchanged. Site scope and member-count tests kept their assertions with a scoped editor.
- `project-spec.md`, `project-architecture.md`: no contradiction. Architecture does not mention the new "open screen" rule; one line near `:48` would help.

## Set aside

- Names from closed lists still appear in pickers and filters: required by the brief.
- An add-only grant opens a list by URL but has no menu entry: no role or extra permission gives this.

## Test coverage gaps

| File | Type needed | Priority |
|---|---|---|
| `apps/core/crud/definition.py` | integration, M1 combinations | MED |
| `apps/core/crud/views.py` | integration, L1 and L2 | LOW |

## Scoring

| Criterion | Score | Evidence |
|---|---|---|
| Correctness | 8 | M1 |
| Security | 9.5 | server-side checks on every route read |
| Maintainability | 8.5 | one rule in `opens_for`; L3 |
| Performance | 9 | no added queries in lists |
| Test coverage | 7.5 | L1, L2 |
| Code style | 9 | consistent |
| **Weighted** | **8.6** | **PASS** |

Unresolved: does any live account have `task_create` without a maintenance role?
