# Project Context Snapshot

- Generated: `2026-12-28T08:42:04+00:00`
- Source: `workflow-status-sync:/quality`
- Work item: `261228-1454-weekly-plan-board-and-legacy-backlog`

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

- 1. Who is the primary user persona, and what pain point must be solved first?
- 2. Which user journey is highest priority for this sprint (from entry to successful outcome)?
- 3. Which command should become the official local startup command for contributors, and what prerequisites are mandatory?
- 4. Which modules own business-critical logic among: plans/261223-0939-workflow-init, apps/core, apps/planning?
- 5. Can you clarify: Production server, operating system, domain name and certificate approach have not been chosen.?
- 6. Can you clarify: When the legacy site will be accessible for export, and which sites and records its admin account cannot see.?
- 7. Can you clarify: Measurable business success metrics; project-context.md still says TBD, as it does for personas and the key user journey.?
- 8. How should we mitigate this first critical risk: Legacy data migration and P1 acceptance have not been done, so the system cannot yet replace the old site with its hi... -> Get the legacy session early, run the planned 50-record trial per type plus all meter rules, then review import issue...?
<!-- AUTO-BRAINSTORM-END -->

## Operational Runtime Snapshot

- work_item_state: `validation`
- handoff_status: `ready_for_plan`
- lifecycle_stage: `validation`
- lifecycle_status: `ready_for_review`
- active_command: ``
- last_heartbeat_at: `2026-12-28T08:42:03+00:00`
- recovery_command: `/code-review`

## Plan Progress Snapshot

- plan_status_path: `plans\261228-1454-weekly-plan-board-and-legacy-backlog\plan-status.yaml`
- plan_status: `in-progress`
- progress_pct: `20.83`
- active_phase: `02` (not-started)
