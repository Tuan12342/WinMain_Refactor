# Project Context Snapshot

- Generated: `2026-12-24T09:30:19+00:00`
- Source: `workflow-status-sync:/code-review`
- Work item: `261223-0939-workflow-init`

# Project Context

## Metadata
- Project type: `new-project`
- Workflow track: `lite`
- Last updated: `2026-12-23T02:41:58+00:00`

## Why This Project Exists
- Problem statement: Dựng lại WinMain CMMS (quản lý bảo trì, ViCem Bút Sơn) với tính năng như site cũ; không có source và database. Đặc tả: docs/project-spec.md
- Success metrics: TBD - chốt ở /brainstorm.
- Primary users/personas: TBD - chốt ở /brainstorm.
- Key user journey: TBD - chốt ở /brainstorm.

## Discovery Decisions (fill before /plan)
- Chosen direction: Tự viết web app mới, độc lập với Atlas CMMS ở D:/projects/cmms (người dùng chốt 2026-12-23). Django 5.2 LTS + HTMX + PostgreSQL 18, xem ADR-001 trong docs/project-architecture.md.
- Alternatives considered: Odoo Community + module CMMS; bản rút gọn chỉ P1.
- Trade-offs accepted: Tự do về giao diện, đổi lại phải tự làm khung dùng chung và khối lượng lớn hơn.
- Non-goals: Không dựng lại công cụ quản trị của OpenERP (cài module, sửa view, workflow engine).
- Brainstorm confirmed (yes/no): yes

## Scope Contract
- In scope this sprint: P1 trong docs/project-spec.md: Site/phân quyền, tài sản, yêu cầu, phiếu, kế hoạch, thông số, báo cáo.
- Out of scope this sprint: P2, P3, P4 (vẫn thuộc phạm vi dự án). Mua hàng, kho, kế toán để làm sau.
- Constraints (time/budget/compliance): Giữ nguyên hành vi. Chuẩn đối chiếu là site cũ đang chạy (OpenERP 7) và docs/project-spec.md. Cần chuyển toàn bộ dữ liệu.
- Dependencies and owners: Một người làm toàn bộ (track lite). Dữ liệu: chỉ xuất phần admin đang thấy, chưa thực hiện.

## Architecture Snapshot
- System boundaries: TBD - chốt ở /brainstorm.
- Core modules/services: Tài sản, yêu cầu sửa chữa, phiếu công việc, kế hoạch, thông số, báo cáo, Site/phân quyền (chưa có code).
- Data model and storage: TBD - chốt ở /brainstorm.
- External integrations: TBD - chốt ở /brainstorm.
- Security and privacy assumptions: Assume least privilege and PII-safe defaults; validate auth, secrets, and logging exposure.

## Execution Inputs For Workflow
- Plan entry criteria: Discovery reviewed, brainstorm answers captured, and readiness gate passed for the scoped work.
- Test strategy: Run targeted automated tests for changed modules plus regression checks on the critical user journey.
- Release strategy: Deliver in small PRs, require passing tests/review, and stage rollout with rollback ready.
- Rollback strategy: Use revert-ready deployment plan and data-safe rollback steps before merge/release.

## Risks and Mitigations
- High risk 1: Dữ liệu xuất ra thiếu các Site admin không thuộc. -> Người dùng chấp nhận 2026-12-23.
- High risk 2: Làm tất cả với một người. -> Bàn giao theo thứ tự P1 → P4.
- Unknowns requiring research: Website là gì và ai dùng; tài liệu / ảnh chụp nằm ở đâu và đủ đến mức nào; dữ liệu cũ có cần chuyển sang không; công nghệ và nơi triển khai.

<!-- AUTO-BRAINSTORM-START -->
## Brainstorming Questions (Answer Before /plan)

- 1. What is the single most important business outcome this repository must deliver in this sprint?
- 2. Who is the primary user persona, and what pain point must be solved first?
- 3. Which user journey is highest priority for this sprint (from entry to successful outcome)?
- 4. What is the confirmed local startup path (dependencies, env setup, run command) that we should standardize?
- 5. Which modules own business-critical logic among: plans/261223-0939-workflow-init, AGENTS.md, CLAUDE.md?
- 6. Can you clarify: Location of the source code to be refactored, and whether it will be copied here or rewritten from scratch?
- 7. Can you clarify: What 'WinMain' refers to: a Win32 entry point, a main form or window class, or a product name?
- 8. Can you clarify: Language, framework, compiler or IDE version, and target Windows versions?
<!-- AUTO-BRAINSTORM-END -->

## Checklist Before /cook
- [ ] Discovery decisions are explicit and conflict-free
- [ ] Scope and non-goals are agreed
- [ ] Acceptance criteria are testable
- [ ] Critical risks have owners

<!-- AUTO-DISCOVERY-START -->
## Auto Discovery Snapshot

- Generated: `2026-12-23T02:42:43+00:00`
- Source: `document-project deep`
- Root: `D:\projects\WinMain_Refactor`
- Purpose guess (0.45): Purpose is unclear from static signals. Run deeper discovery and inspect business modules.
- Architecture guess: Architecture appears mixed or monolithic; deeper scan may be required for precise boundaries.

### Top-level Structure

- `docs`
- `plans`

### Detected Stacks

- Unknown

### Dominant Languages

- Unknown

### Serious Findings

- [high] Missing README. Onboarding and architecture comprehension will be slow.
- [medium] No obvious automated test footprint found.
- [low] No CI workflow directory detected (.github/workflows).

### Next Actions

- Update docs/project-context.md using this scan output before /plan
- Run /check-readiness and resolve high-risk findings before /cook
- Create a targeted plan with /plan referencing this scan

### Startup Hints

- No startup hints detected

### Repository Index

- `plans/261223-0939-workflow-init`: unknown (files: 10)
- `AGENTS.md`: unknown (files: 1)
- `CLAUDE.md`: unknown (files: 1)
- `docs/project-context.md`: unknown (files: 1)
- `docs/sharded`: unknown (files: 1)
- `plans/project-scan-report.json`: unknown (files: 1)
- `plans/project-scan-report.yaml`: unknown (files: 1)
- `plans/work-items.yaml`: unknown (files: 1)
- `plans/workflow-init-report.json`: unknown (files: 1)
- `plans/workflow-init-report.yaml`: unknown (files: 1)
- `plans/workflow-status.yaml`: unknown (files: 1)
- `plans/project-analysis-input.json`: unknown (files: 1)

### AI Synthesis

- overall_confidence: 0.35 (gate_pass=False)
- purpose: Purpose cannot be established: the repository contains no source code, only workflow scaffolding generated on 2026-12-23. The folder name 'WinMain_Refactor' suggests a planned refactor of a Windows desktop application (WinMain is the Win32 GUI entry point, or possibly the name of a main form). That is inference from the name alone. docs/project-context.md leaves the problem statement, personas, success metrics and scope blank, so no business problem is documented.
- architecture: There is no application architecture to describe. No source files, build manifests, runtime surfaces, data stores or external integrations were found. The scanner's guess of 'mixed or monolithic' has no code behind it and should be disregarded. What exists is a documentation and planning scaffold in three parts: (1) agent instructions in CLAUDE.md and AGENTS.md; (2) docs/, holding a mostly blank project-context.md and an empty shard index; (3) plans/, holding workflow state, scan reports and one work item in 'discovery' with a 'draft' handoff. The directory is not a git repository. The .claude directory exists but its contents were not inspected.

### Brainstorm Questions

- 1. What is the single most important business outcome this repository must deliver in this sprint?
- 2. Who is the primary user persona, and what pain point must be solved first?
- 3. Which user journey is highest priority for this sprint (from entry to successful outcome)?
- 4. What is the confirmed local startup path (dependencies, env setup, run command) that we should standardize?
- 5. Which modules own business-critical logic among: plans/261223-0939-workflow-init, AGENTS.md, CLAUDE.md?
- 6. Can you clarify: Location of the source code to be refactored, and whether it will be copied here or rewritten from scratch?
- 7. Can you clarify: What 'WinMain' refers to: a Win32 entry point, a main form or window class, or a product name?
- 8. Can you clarify: Language, framework, compiler or IDE version, and target Windows versions?

<!-- AUTO-DISCOVERY-END -->

## Operational Runtime Snapshot

- work_item_state: `validation`
- handoff_status: `ready_for_plan`
- lifecycle_stage: `validation`
- lifecycle_status: `ready_for_test`
- active_command: ``
- last_heartbeat_at: `2026-12-24T09:30:19+00:00`
- recovery_command: `/quality --strict`

## Plan Progress Snapshot

- plan_status_path: `plans\261223-0939-workflow-init\plan-status.yaml`
- plan_status: `in-progress`
- progress_pct: `75.61`
- active_phase: `09` (not-started)
