## Design System: 261228-1454-weekly-plan-board-and-legacy-backlog

- **Handoff Source:** D:\projects\WinMain_Refactor\plans\261228-1454-weekly-plan-board-and-legacy-backlog\brainstorm\decision-handoff.json
- **Handoff Status:** ready_for_plan

### System
- **Mode:** enterprise-workbench
- **Platform:** cross-platform
- **Density:** dense
- **Motion:** low
- **Tone:** authoritative and calm
- **Principle:** Optimize for scanability, hierarchy, and operator confidence.
- **Principle:** Use dense layouts only when every control earns its place.
- **Principle:** Favor stable patterns over novelty in high-frequency workflows.

### Product Frame
- **Domain:** operations
- **Summary:** Đơn vị làm việc thật là danh sách việc trong tuần của một xưởng, nhưng web bắt làm từng phiếu; 929 phiếu cũ quá hạn làm danh sách mất nghĩa.
- **Primary Users:** operators managing queues, managers reviewing performance
- **Primary Jobs:** Tách phiếu tồn từ web cũ, Lập, duyệt, làm, đóng việc của cả tuần trên một màn hình
- **Constraints:** Tabler + HTMX, không build Node (ADR-001), CSP cấm nội tuyến, Bản thật đang chạy từ 2026-12-25

### Information Architecture
- **Navigation Model:** global nav plus dense content canvas with inspector support
- **Entry Points:** overview dashboard, deep link into queue or record, saved view
- **Zone:** filter rail - narrows the working set fast
- **Zone:** primary canvas - shows the highest-value table, board, or timeline
- **Zone:** inspector - keeps details and actions near the current record
- **Handoff Note:** Bảo trì › Kế hoạch tuần
- **Handoff Note:** Cấu hình › Xưởng lập kế hoạch tuần

### Sitemap
- **/weekly/:** tuần này của xưởng. Includes: 
- **/weekly/<xưởng>/<tuần>/:** bảng tuần. Includes: 
- **/weekly/workshops/:** khai xưởng. Includes: 

### Screen Inventory
- **Bảng tuần:** Brainstorm-approved screen or overlay. Blocks: 
- **Dán nhiều dòng:** Brainstorm-approved screen or overlay. Blocks: 
- **Danh sách và form xưởng:** Brainstorm-approved screen or overlay. Blocks: 
- **Bản in A4:** Brainstorm-approved screen or overlay. Blocks: 

### Primary User Flows
- **Nhập dòng → gửi → duyệt → tích xong → đóng:** . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.
- **Trả lại, rút lại, từ chối đóng:** . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.

### Interaction Contract
- **Buttons:** Primary buttons advance the main task and stay closest to the active object. | Queue and approval actions should keep the selected record visible after success. | Secondary buttons preserve context and avoid competing with the main action. | Destructive buttons require high-contrast labeling and consequence text.
- **Modals:** Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- **Notifications:** Inline validation appears before toasts for form or input problems. | Success toasts confirm completion and never carry the only next step. | Persistent banners are reserved for degraded system state, compliance, or queue-wide risk.
- **State Model:** empty, loading, error, success, disabled
- **Contract Note:** Enter thêm dòng, không tải lại trang
- **Contract Note:** Mất mạng giữ nguyên chữ đang gõ
- **Contract Note:** Thao tác nhiều dòng báo lý do từng dòng

### Concept Options
- **Bảng kế hoạch tuần:** Brainstorm-approved design direction.. Best when: This direction was recorded in brainstorm handoff.. Watchouts: Backfill explicit trade-offs if not already documented.
- **Chỉ thao tác hàng loạt:** Brainstorm-approved design direction.. Best when: This direction was recorded in brainstorm handoff.. Watchouts: Backfill explicit trade-offs if not already documented.
- **Chỉ đổi giao diện:** Brainstorm-approved design direction.. Best when: This direction was recorded in brainstorm handoff.. Watchouts: Backfill explicit trade-offs if not already documented.

### Selected Concept
- **Name:** Bảng kế hoạch tuần
- **Description:** Một màn hình cho một xưởng và một tuần.
- **Rationale:** Người dùng chốt 2026-12-28.

### Rejected Concepts
- **Chỉ thao tác hàng loạt:** Nhập vẫn chậm
- **Chỉ đổi giao diện:** Không đổi số thao tác

### Trust Signals
- Queue state, selected record state, and audit state must stay in sync.
- Bulk and risky actions need clear confirmation and recovery.
- Degraded system state should use durable messaging, not transient toasts.

### Phase Hydration Hints
- **Requirements:** High-frequency work should minimize context switching while preserving auditability. | Queue-wide issues must remain visible after record-level actions.
- **Architecture:** Keep filters, queue, detail, and audit layers connected. | Model saved views and queue transitions before visual polish.
- **Implementation:** Update queue and summary state immediately after record actions. | Preserve rollback or escalation paths after risky changes.
- **Success Checks:** Users can triage without losing context. | Audit state survives queue transitions. | Risky actions remain recoverable after confirmation.

### Pattern
- **Name:** Operational Workbench
- **Sections:** Global filters > KPI strip > primary table or board > inspector pane > audit activity
- **CTA Placement:** Toolbar actions and contextual row actions
- **Conversion Focus:** Optimize for task throughput, confidence, and error prevention.

### Style
- **Name:** Operational Clarity
- **Keywords:** dense but stable grids, disciplined spacing, clear grouping, restrained emphasis, status-forward UI
- **Best For:** B2B workbenches, admin products, operational dashboards, analyst surfaces, workflow-heavy products
- **Performance:** Excellent | **Accessibility:** WCAG AA or better with explicit status semantics

### Colors
| Role | Hex |
|------|-----|
| Primary | #0F62FE |
| Secondary | #525252 |
| CTA | #0F62FE |
| Background | #F4F4F4 |
| Text | #161616 |

*Notes: Neutral productivity surfaces, restrained accent usage, status colors reserved for real system state.*

### Typography
- **Heading:** IBM Plex Sans
- **Body:** IBM Plex Sans
- **Mood:** precise, operational, high-trust, enterprise
- **Best For:** B2B dashboards, admin panels, operations consoles, data-heavy workflows

### Final UI Contract
- **Recommended Direction:** Bảng kế hoạch tuần
- **Content Hierarchy:** Global filters | KPI strip | primary table or board | inspector pane | audit activity
- **Block Interactions:** Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- **Button Behaviors:** Primary buttons advance the main task and stay closest to the active object. | Queue and approval actions should keep the selected record visible after success. | Secondary buttons preserve context and avoid competing with the main action. | Destructive buttons require high-contrast labeling and consequence text.
- **Modal Behaviors:** Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- **Notification Behaviors:** Inline validation appears before toasts for form or input problems. | Success toasts confirm completion and never carry the only next step. | Persistent banners are reserved for degraded system state, compliance, or queue-wide risk.
- **Responsive Strategy:** Từ 768px là bảng; dưới 768px mỗi việc một khối
- **Motion Guidelines:** Use low motion and reserve transitions for table state, drawers, and confirmations.
- **Ui Decisions:** Một nút chính theo tình huống | Dòng nhập luôn mở ở cuối bảng
- **Accessibility Constraints:** Dùng hết bằng bàn phím | axe không có serious/critical | Vùng bấm 44px trên điện thoại
- **State Matrix:** empty | loading | error | success | disabled

### Key Effects
Table sort, sticky headers, filter chips, progressive disclosure

### Avoid (Anti-patterns)
- Light mode default + No transaction status

### Decision Checkpoints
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

### Pre-Delivery Checklist
- [ ] No emojis as icons (use SVG: Heroicons/Lucide)
- [ ] cursor-pointer on all clickable elements
- [ ] Hover states with smooth transitions (150-300ms)
- [ ] Light mode: text contrast 4.5:1 minimum
- [ ] Focus states visible for keyboard nav
- [ ] prefers-reduced-motion respected
- [ ] Responsive: 375px, 768px, 1024px, 1440px
