## Design System: 261228-0851-ui-redesign-vicem-brand

- **Handoff Source:** D:\projects\WinMain_Refactor\plans\261228-0851-ui-redesign-vicem-brand\brainstorm\decision-handoff.json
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
- **Summary:** Giao diện web CMMS khó dùng: menu hơn 30 mục mở hết, bảng phiếu 15 cột tràn ngang, Trao đổi nằm cuối trang dài, không có nhận diện ViCem.
- **Primary Users:** operators managing queues, managers reviewing performance
- **Primary Jobs:** Giao diện theo nhận diện ViCem Bút Sơn, Danh sách và chi tiết phiếu dùng nhanh hơn
- **Constraints:** Tabler + HTMX, không build Node (ADR-001), CSP cấm style nội tuyến, Bản thật đang chạy từ 2026-12-25

### Information Architecture
- **Navigation Model:** global nav plus dense content canvas with inspector support
- **Entry Points:** overview dashboard, deep link into queue or record, saved view
- **Zone:** filter rail - narrows the working set fast
- **Zone:** primary canvas - shows the highest-value table, board, or timeline
- **Zone:** inspector - keeps details and actions near the current record
- **Handoff Note:** Menu trái 8 nhóm; danh sách → chi tiết; đường dẫn trên thanh đầu

### Sitemap
- **Bảng làm việc:** Brainstorm-approved navigation surface. Includes: 
- **Yêu cầu sửa chữa:** Brainstorm-approved navigation surface. Includes: 
- **Bảo trì:** Brainstorm-approved navigation surface. Includes: 
- **Tài sản:** Brainstorm-approved navigation surface. Includes: 
- **Quản lý sử dụng:** Brainstorm-approved navigation surface. Includes: 
- **Kho:** Brainstorm-approved navigation surface. Includes: 
- **Báo cáo:** Brainstorm-approved navigation surface. Includes: 
- **Cấu hình:** Brainstorm-approved navigation surface. Includes: 

### Screen Inventory
- **Đăng nhập:** Brainstorm-approved screen or overlay. Blocks: 
- **Bảng làm việc:** Brainstorm-approved screen or overlay. Blocks: 
- **Danh sách (khung chung):** Brainstorm-approved screen or overlay. Blocks: 
- **Chi tiết phiếu:** Brainstorm-approved screen or overlay. Blocks: 

### Primary User Flows
- **Bảng làm việc → Việc của tôi → phiếu:** . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.
- **Menu → Phiếu công việc → tab → phiếu → nút chuyển trạng thái:** . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.

### Interaction Contract
- **Buttons:** Primary buttons advance the main task and stay closest to the active object. | Queue and approval actions should keep the selected record visible after success. | Secondary buttons preserve context and avoid competing with the main action. | Destructive buttons require high-contrast labeling and consequence text.
- **Modals:** Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- **Notifications:** Inline validation appears before toasts for form or input problems. | Success toasts confirm completion and never carry the only next step. | Persistent banners are reserved for degraded system state, compliance, or queue-wide risk.
- **State Model:** empty, loading, error, success, disabled
- **Contract Note:** Một nút chính mỗi màn hình, đứng trước
- **Contract Note:** Tab thay preset, giữ bộ lọc khác
- **Contract Note:** Thanh tiến trình chỉ để xem

### Concept Options
- **A, tinh chỉnh bản hiện tại:** Brainstorm-approved design direction.. Best when: This direction was recorded in brainstorm handoff.. Watchouts: Backfill explicit trade-offs if not already documented.
- **B, nhận diện ViCem:** Brainstorm-approved design direction.. Best when: This direction was recorded in brainstorm handoff.. Watchouts: Backfill explicit trade-offs if not already documented.
- **C, menu ngang:** Brainstorm-approved design direction.. Best when: This direction was recorded in brainstorm handoff.. Watchouts: Backfill explicit trade-offs if not already documented.

### Selected Concept
- **Name:** Hướng B, nhận diện ViCem
- **Description:** Menu trái nền tối, logo vàng, nút xanh cổ vịt.
- **Rationale:** Người dùng chọn ngày 2026-12-28.

### Rejected Concepts
- **A, tinh chỉnh bản hiện tại:** Ít thay đổi nhất
- **C, menu ngang:** 8 nhóm khó xếp ở màn hình hẹp, phải làm quen lại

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
- **Recommended Direction:** Hướng B, nhận diện ViCem
- **Content Hierarchy:** Global filters | KPI strip | primary table or board | inspector pane | audit activity
- **Block Interactions:** Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- **Button Behaviors:** Primary buttons advance the main task and stay closest to the active object. | Queue and approval actions should keep the selected record visible after success. | Secondary buttons preserve context and avoid competing with the main action. | Destructive buttons require high-contrast labeling and consequence text.
- **Modal Behaviors:** Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- **Notification Behaviors:** Inline validation appears before toasts for form or input problems. | Success toasts confirm completion and never carry the only next step. | Persistent banners are reserved for degraded system state, compliance, or queue-wide risk.
- **Responsive Strategy:** Từ 992px menu cố định và hai cột; dưới 992px một cột; dưới 768px danh sách thành khối
- **Motion Guidelines:** Use low motion and reserve transitions for table state, drawers, and confirmations.
- **Ui Decisions:** Menu gập theo nhóm | Bảng phiếu hàng hai dòng | 7 tab phiếu, Chờ tôi duyệt chỉ hiện với người có quyền duyệt | Hàng lọc phiếu hiện sẵn Trạng thái và Người giải quyết
- **Accessibility Constraints:** Tương phản chữ 4.5:1 | Focus trong menu tối dùng #F0D99A | axe không có serious/critical
- **State Matrix:** empty | loading | error | success | disabled

### Key Effects
Table sort, sticky headers, filter chips, progressive disclosure

### Avoid (Anti-patterns)
- Low-quality imagery + Outdated hours

### Decision Checkpoints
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

### Pre-Delivery Checklist
- [ ] No emojis as icons (use SVG: Heroicons/Lucide)
- [ ] cursor-pointer on all clickable elements
- [ ] Hover states with smooth transitions (150-300ms)
- [ ] Light mode: text contrast 4.5:1 minimum
- [ ] Focus states visible for keyboard nav
- [ ] prefers-reduced-motion respected
- [ ] Responsive: 375px, 768px, 1024px, 1440px
