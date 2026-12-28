# 261228-0851-ui-redesign-vicem-brand Plan-Ready UI Blocks

- Handoff source: D:\projects\WinMain_Refactor\plans\261228-0851-ui-redesign-vicem-brand\brainstorm\decision-handoff.json
- Handoff status: ready_for_plan

## Planning Snapshot

- System mode: enterprise-workbench
- Platform family: cross-platform
- Tone: authoritative and calm
- Recommended direction: Hướng B, nhận diện ViCem
- Product domain: operations
- Product summary: Giao diện web CMMS khó dùng: menu hơn 30 mục mở hết, bảng phiếu 15 cột tràn ngang, Trao đổi nằm cuối trang dài, không có nhận diện ViCem.
- Primary users: operators managing queues, managers reviewing performance
- Primary jobs: Giao diện theo nhận diện ViCem Bút Sơn, Danh sách và chi tiết phiếu dùng nhanh hơn
- Selected concept: Hướng B, nhận diện ViCem
- Concept rationale: Người dùng chọn ngày 2026-12-28.

## Information Architecture

- Navigation model: global nav plus dense content canvas with inspector support
- Entry points: overview dashboard, deep link into queue or record, saved view
- Zone filter rail: narrows the working set fast
- Zone primary canvas: shows the highest-value table, board, or timeline
- Zone inspector: keeps details and actions near the current record
- Handoff note: Menu trái 8 nhóm; danh sách → chi tiết; đường dẫn trên thanh đầu

## Sitemap

- Bảng làm việc: Brainstorm-approved navigation surface. Includes: 
- Yêu cầu sửa chữa: Brainstorm-approved navigation surface. Includes: 
- Bảo trì: Brainstorm-approved navigation surface. Includes: 
- Tài sản: Brainstorm-approved navigation surface. Includes: 
- Quản lý sử dụng: Brainstorm-approved navigation surface. Includes: 
- Kho: Brainstorm-approved navigation surface. Includes: 
- Báo cáo: Brainstorm-approved navigation surface. Includes: 
- Cấu hình: Brainstorm-approved navigation surface. Includes: 

## Screen Inventory

- Đăng nhập: Brainstorm-approved screen or overlay. Blocks: 
- Bảng làm việc: Brainstorm-approved screen or overlay. Blocks: 
- Danh sách (khung chung): Brainstorm-approved screen or overlay. Blocks: 
- Chi tiết phiếu: Brainstorm-approved screen or overlay. Blocks: 

## Primary User Flows

- Bảng làm việc → Việc của tôi → phiếu: . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.
- Menu → Phiếu công việc → tab → phiếu → nút chuyển trạng thái: . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.

## Interaction Contract

- Buttons: Primary buttons advance the main task and stay closest to the active object. | Queue and approval actions should keep the selected record visible after success. | Secondary buttons preserve context and avoid competing with the main action. | Destructive buttons require high-contrast labeling and consequence text.
- Modals: Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- Notifications: Inline validation appears before toasts for form or input problems. | Success toasts confirm completion and never carry the only next step. | Persistent banners are reserved for degraded system state, compliance, or queue-wide risk.
- State model: empty, loading, error, success, disabled
- Contract note: Một nút chính mỗi màn hình, đứng trước
- Contract note: Tab thay preset, giữ bộ lọc khác
- Contract note: Thanh tiến trình chỉ để xem

## Rejected Concepts

- A, tinh chỉnh bản hiện tại: Ít thay đổi nhất
- C, menu ngang: 8 nhóm khó xếp ở màn hình hẹp, phải làm quen lại

## Trust Signals

- Queue state, selected record state, and audit state must stay in sync.
- Bulk and risky actions need clear confirmation and recovery.
- Degraded system state should use durable messaging, not transient toasts.

## Phase Hydration Hints

- Requirements: High-frequency work should minimize context switching while preserving auditability. | Queue-wide issues must remain visible after record-level actions.
- Architecture: Keep filters, queue, detail, and audit layers connected. | Model saved views and queue transitions before visual polish.
- Implementation: Update queue and summary state immediately after record actions. | Preserve rollback or escalation paths after risky changes.
- Success Checks: Users can triage without losing context. | Audit state survives queue transitions. | Risky actions remain recoverable after confirmation.

## Design-System Decisions

- Pattern: Operational Workbench | Sections: Global filters > KPI strip > primary table or board > inspector pane > audit activity | CTA: Toolbar actions and contextual row actions
- Style direction: Operational Clarity | Keywords: dense but stable grids, disciplined spacing, clear grouping, restrained emphasis, status-forward UI
- Colors: primary #0F62FE, secondary #525252, CTA #0F62FE, background #F4F4F4, text #161616
- Typography: heading IBM Plex Sans, body IBM Plex Sans
- Key effects: Table sort, sticky headers, filter chips, progressive disclosure

## Implementation Notes

- Content Hierarchy: Global filters | KPI strip | primary table or board | inspector pane | audit activity
- Block Interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Button Behaviors: Primary buttons advance the main task and stay closest to the active object. | Queue and approval actions should keep the selected record visible after success. | Secondary buttons preserve context and avoid competing with the main action. | Destructive buttons require high-contrast labeling and consequence text.
- Modal Behaviors: Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- Notification Behaviors: Inline validation appears before toasts for form or input problems. | Success toasts confirm completion and never carry the only next step. | Persistent banners are reserved for degraded system state, compliance, or queue-wide risk.
- Responsive Strategy: Từ 992px menu cố định và hai cột; dưới 992px một cột; dưới 768px danh sách thành khối
- Motion Guidelines: Use low motion and reserve transitions for table state, drawers, and confirmations.
- Ui Decisions: Menu gập theo nhóm | Bảng phiếu hàng hai dòng | 7 tab phiếu, Chờ tôi duyệt chỉ hiện với người có quyền duyệt | Hàng lọc phiếu hiện sẵn Trạng thái và Người giải quyết

## Accessibility And States

- Accessibility Constraints: Tương phản chữ 4.5:1 | Focus trong menu tối dùng #F0D99A | axe không có serious/critical
- State Matrix: empty | loading | error | success | disabled

## Plan Acceptance Gates

- Confirm the primary user and the riskiest task path.
- Confirm navigation depth before detailing visuals.
- Choose one concept direction to carry into final UI spec: Command Center, Calm Analyst, Decision Desk.
- Lock button, modal, and notification behavior before visual polish.
- SC-UI-1
- SC-UI-2
- SC-UI-3
- SC-UI-4
- SC-UI-5
- SC-UI-6
