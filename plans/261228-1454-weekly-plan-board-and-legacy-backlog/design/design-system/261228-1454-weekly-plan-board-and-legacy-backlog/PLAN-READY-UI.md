# 261228-1454-weekly-plan-board-and-legacy-backlog Plan-Ready UI Blocks

- Handoff source: D:\projects\WinMain_Refactor\plans\261228-1454-weekly-plan-board-and-legacy-backlog\brainstorm\decision-handoff.json
- Handoff status: ready_for_plan

## Planning Snapshot

- System mode: enterprise-workbench
- Platform family: cross-platform
- Tone: authoritative and calm
- Recommended direction: Bảng kế hoạch tuần
- Product domain: operations
- Product summary: Đơn vị làm việc thật là danh sách việc trong tuần của một xưởng, nhưng web bắt làm từng phiếu; 929 phiếu cũ quá hạn làm danh sách mất nghĩa.
- Primary users: operators managing queues, managers reviewing performance
- Primary jobs: Tách phiếu tồn từ web cũ, Lập, duyệt, làm, đóng việc của cả tuần trên một màn hình
- Selected concept: Bảng kế hoạch tuần
- Concept rationale: Người dùng chốt 2026-12-28.

## Information Architecture

- Navigation model: global nav plus dense content canvas with inspector support
- Entry points: overview dashboard, deep link into queue or record, saved view
- Zone filter rail: narrows the working set fast
- Zone primary canvas: shows the highest-value table, board, or timeline
- Zone inspector: keeps details and actions near the current record
- Handoff note: Bảo trì › Kế hoạch tuần
- Handoff note: Cấu hình › Xưởng lập kế hoạch tuần

## Sitemap

- /weekly/: tuần này của xưởng. Includes: 
- /weekly/<xưởng>/<tuần>/: bảng tuần. Includes: 
- /weekly/workshops/: khai xưởng. Includes: 

## Screen Inventory

- Bảng tuần: Brainstorm-approved screen or overlay. Blocks: 
- Dán nhiều dòng: Brainstorm-approved screen or overlay. Blocks: 
- Danh sách và form xưởng: Brainstorm-approved screen or overlay. Blocks: 
- Bản in A4: Brainstorm-approved screen or overlay. Blocks: 

## Primary User Flows

- Nhập dòng → gửi → duyệt → tích xong → đóng: . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.
- Trả lại, rút lại, từ chối đóng: . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.

## Interaction Contract

- Buttons: Primary buttons advance the main task and stay closest to the active object. | Queue and approval actions should keep the selected record visible after success. | Secondary buttons preserve context and avoid competing with the main action. | Destructive buttons require high-contrast labeling and consequence text.
- Modals: Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- Notifications: Inline validation appears before toasts for form or input problems. | Success toasts confirm completion and never carry the only next step. | Persistent banners are reserved for degraded system state, compliance, or queue-wide risk.
- State model: empty, loading, error, success, disabled
- Contract note: Enter thêm dòng, không tải lại trang
- Contract note: Mất mạng giữ nguyên chữ đang gõ
- Contract note: Thao tác nhiều dòng báo lý do từng dòng

## Rejected Concepts

- Chỉ thao tác hàng loạt: Nhập vẫn chậm
- Chỉ đổi giao diện: Không đổi số thao tác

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
- Responsive Strategy: Từ 768px là bảng; dưới 768px mỗi việc một khối
- Motion Guidelines: Use low motion and reserve transitions for table state, drawers, and confirmations.
- Ui Decisions: Một nút chính theo tình huống | Dòng nhập luôn mở ở cuối bảng

## Accessibility And States

- Accessibility Constraints: Dùng hết bằng bàn phím | axe không có serious/critical | Vùng bấm 44px trên điện thoại
- State Matrix: empty | loading | error | success | disabled

## Plan Acceptance Gates

- Confirm the primary user and the riskiest task path.
- Confirm navigation depth before detailing visuals.
- Choose one concept direction to carry into final UI spec: Command Center, Calm Analyst, Decision Desk.
- Lock button, modal, and notification behavior before visual polish.
- SC-OLD-1
- SC-WK-1
- SC-WK-2
- SC-WK-3
- SC-WK-4
- SC-USE-1
