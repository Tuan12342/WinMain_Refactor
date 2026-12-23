## Design System: 261223-0939-workflow-init

- **Handoff Source:** D:\projects\WinMain_Refactor\plans\261223-0939-workflow-init\brainstorm\decision-handoff.json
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
- **Summary:** Dựng lại WinMain CMMS (quản lý bảo trì, ViCem Bút Sơn, OpenERP 7) thành web app mới có tính năng như site cũ; không có source và database.
- **Primary Users:** Nhân viên sản xuất gửi yêu cầu sửa chữa, Nhân viên bảo trì thực hiện phiếu, Trưởng nhóm/quản lý kiểm tra, mở, duyệt đóng phiếu, Quản lý tài sản, Lãnh đạo chỉ xem và lấy báo cáo, Quản trị hệ thống
- **Primary Jobs:** Tính năng và quy tắc nghiệp vụ giống site cũ, Chuyển toàn bộ dữ liệu đang có
- **Constraints:** Một người làm (track lite), Không dùng Odoo, Không có bản sao lưu DB; chỉ xuất phần admin đang thấy, chấp nhận thiếu, Không thử thêm và không xóa ZZTEST trên site cũ, Độc lập với Atlas CMMS ở D:/projects/cmms; không chép mã AGPL

### Information Architecture
- **Navigation Model:** Sidebar theo nhóm menu của site cũ; danh sách → chi tiết nhiều tab; ẩn mục người dùng không có quyền
- **Entry Points:** Đăng nhập → Bảng làm việc của tôi, Link trực tiếp tới phiếu/yêu cầu/tài sản
- **Zone:** filter rail - narrows the working set fast
- **Zone:** primary canvas - shows the highest-value table, board, or timeline
- **Zone:** inspector - keeps details and actions near the current record
- **Handoff Note:** Giữ 6 nhóm menu gốc của site cũ; các nhóm P4 đang ẩn thêm sau

### Sitemap
- **Quản lý bảo trì:** Brainstorm-approved navigation surface. Includes: 
- **Báo cáo:** Brainstorm-approved navigation surface. Includes: 
- **Thiết lập:** Brainstorm-approved navigation surface. Includes: 

### Screen Inventory
- **Đăng nhập, đổi mật khẩu lần đầu:** Brainstorm-approved screen or overlay. Blocks: 
- **Bảng làm việc của tôi:** Brainstorm-approved screen or overlay. Blocks: 
- **Tài sản:** cây, danh sách theo lớp, form nhiều tab, hộp thoại Thay Đổi Vị Trí. Blocks: 
- **Yêu cầu sửa chữa:** danh sách, form Gửi, form Giải quyết. Blocks: 
- **Phiếu công việc:** danh sách, kanban, lịch, biểu đồ, form nhiều tab. Blocks: 
- **Kế hoạch bảo trì:** danh sách, form, form luật thời gian/thông số/sự kiện. Blocks: 
- **Thông số:** danh sách, form cập nhật nhanh, lịch sử, 2 biểu đồ. Blocks: 
- **Báo cáo:** M1 đến M5, tuổi thọ thiết bị. Blocks: 
- **Danh mục, người dùng, nhân viên, Site, cấu hình chung:** Brainstorm-approved screen or overlay. Blocks: 

### Primary User Flows
- **Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng:** . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.
- **Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số:** . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.
- **Nhập thông số → cập nhật lịch sử và biểu đồ:** . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.

### Interaction Contract
- **Buttons:** Nút chuyển trạng thái nằm ở đầu form, máy chủ kiểm tra lại quyền và trạng thái | Thứ tự nút: nút chính trước, Huỷ sau (người dùng Windows)
- **Modals:** Chỉ dùng cho xác nhận hành động khó đảo ngược và Thay Đổi Vị Trí
- **Notifications:** Toast báo đã lưu; lỗi chặn thao tác hiện thành thông báo cố định trong form
- **State Model:** empty, loading, error, success, disabled
- **Contract Note:** State model: empty, loading, error, success, disabled

### Concept Options
- **Command Center:** Dense operational surface with strong queue hierarchy.. Best when: High-frequency operators need throughput.. Watchouts: Can intimidate lighter-use roles.
- **Calm Analyst:** Cleaner workbench with more breathing room and strong summaries.. Best when: Teams review data more than they batch-edit it.. Watchouts: Risks hiding needed bulk controls.
- **Decision Desk:** Detail-first layout that keeps inspector and audit trail prominent.. Best when: Approvals and traceability matter most.. Watchouts: Can slow down quick triage if overused.

### Selected Concept
- **Name:** Tự viết web app
- **Description:** Khung dùng chung (danh sách, lọc, nhóm, xuất Excel, phân quyền, trao đổi) làm trước, nghiệp vụ làm sau.
- **Rationale:** Người dùng chọn ngày 2026-12-23.

### Rejected Concepts
- **Odoo Community + module CMMS (đề xuất ban đầu, người dùng không chọn):** 
- **Bản rút gọn chỉ P1:** 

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
- **Recommended Direction:** Tự viết web app
- **Content Hierarchy:** Global filters | KPI strip | primary table or board | inspector pane | audit activity
- **Block Interactions:** Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- **Button Behaviors:** Nút chuyển trạng thái nằm ở đầu form, máy chủ kiểm tra lại quyền và trạng thái | Thứ tự nút: nút chính trước, Huỷ sau (người dùng Windows)
- **Modal Behaviors:** Chỉ dùng cho xác nhận hành động khó đảo ngược và Thay Đổi Vị Trí
- **Notification Behaviors:** Toast báo đã lưu; lỗi chặn thao tác hiện thành thông báo cố định trong form
- **Responsive Strategy:** Ưu tiên máy tính; danh sách phiếu, form phiếu, gửi yêu cầu và nhập thông số dùng được ở bề ngang 375px
- **Motion Guidelines:** Use low motion and reserve transitions for table state, drawers, and confirmations.
- **Ui Decisions:** Dùng Tabler/Bootstrap 5, không build Node | Danh sách dày, form nhiều tab, thao tác theo trạng thái ở đầu form | Giao diện tiếng Việt, ngày dd-mm-yyyy, phân cách nghìn bằng dấu phẩy
- **Accessibility Constraints:** Tương phản chữ 4.5:1 | Dùng được bằng bàn phím, thấy rõ focus | Trạng thái luôn có chữ, không chỉ dựa vào màu | Vùng bấm tối thiểu 24px, 44px trên điện thoại
- **State Matrix:** empty | loading | error | success | disabled

### Key Effects
Subtle hover, row highlight, inline validation, low-drama transitions (120-180ms)

### Avoid (Anti-patterns)
- Complex signup + No preview

### Decision Checkpoints
- Confirm the primary user and the riskiest task path.
- Confirm navigation depth before detailing visuals.
- Choose one concept direction to carry into final UI spec: Command Center, Calm Analyst, Decision Desk.
- Lock button, modal, and notification behavior before visual polish.
- SC-001
- SC-002
- SC-003
- SC-004

### Pre-Delivery Checklist
- [ ] No emojis as icons (use SVG: Heroicons/Lucide)
- [ ] cursor-pointer on all clickable elements
- [ ] Hover states with smooth transitions (150-300ms)
- [ ] Light mode: text contrast 4.5:1 minimum
- [ ] Focus states visible for keyboard nav
- [ ] prefers-reduced-motion respected
- [ ] Responsive: 375px, 768px, 1024px, 1440px
