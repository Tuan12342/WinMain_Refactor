# 261223-0939-workflow-init Plan-Ready UI Blocks

- Handoff source: D:\projects\WinMain_Refactor\plans\261223-0939-workflow-init\brainstorm\decision-handoff.json
- Handoff status: ready_for_plan

## Planning Snapshot

- System mode: enterprise-workbench
- Platform family: cross-platform
- Tone: authoritative and calm
- Recommended direction: Tự viết web app
- Product domain: operations
- Product summary: Dựng lại WinMain CMMS (quản lý bảo trì, ViCem Bút Sơn, OpenERP 7) thành web app mới có tính năng như site cũ; không có source và database.
- Primary users: Nhân viên sản xuất gửi yêu cầu sửa chữa, Nhân viên bảo trì thực hiện phiếu, Trưởng nhóm/quản lý kiểm tra, mở, duyệt đóng phiếu, Quản lý tài sản, Lãnh đạo chỉ xem và lấy báo cáo, Quản trị hệ thống
- Primary jobs: Tính năng và quy tắc nghiệp vụ giống site cũ, Chuyển toàn bộ dữ liệu đang có
- Selected concept: Tự viết web app
- Concept rationale: Người dùng chọn ngày 2026-12-23.

## Information Architecture

- Navigation model: Sidebar theo nhóm menu của site cũ; danh sách → chi tiết nhiều tab; ẩn mục người dùng không có quyền
- Entry points: Đăng nhập → Bảng làm việc của tôi, Link trực tiếp tới phiếu/yêu cầu/tài sản
- Zone filter rail: narrows the working set fast
- Zone primary canvas: shows the highest-value table, board, or timeline
- Zone inspector: keeps details and actions near the current record
- Handoff note: Giữ 6 nhóm menu gốc của site cũ; các nhóm P4 đang ẩn thêm sau

## Sitemap

- Quản lý bảo trì: Brainstorm-approved navigation surface. Includes: 
- Báo cáo: Brainstorm-approved navigation surface. Includes: 
- Thiết lập: Brainstorm-approved navigation surface. Includes: 

## Screen Inventory

- Đăng nhập, đổi mật khẩu lần đầu: Brainstorm-approved screen or overlay. Blocks: 
- Bảng làm việc của tôi: Brainstorm-approved screen or overlay. Blocks: 
- Tài sản: cây, danh sách theo lớp, form nhiều tab, hộp thoại Thay Đổi Vị Trí. Blocks: 
- Yêu cầu sửa chữa: danh sách, form Gửi, form Giải quyết. Blocks: 
- Phiếu công việc: danh sách, kanban, lịch, biểu đồ, form nhiều tab. Blocks: 
- Kế hoạch bảo trì: danh sách, form, form luật thời gian/thông số/sự kiện. Blocks: 
- Thông số: danh sách, form cập nhật nhanh, lịch sử, 2 biểu đồ. Blocks: 
- Báo cáo: M1 đến M5, tuổi thọ thiết bị. Blocks: 
- Danh mục, người dùng, nhân viên, Site, cấu hình chung: Brainstorm-approved screen or overlay. Blocks: 

## Primary User Flows

- Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng: . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.
- Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số: . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.
- Nhập thông số → cập nhật lịch sử và biểu đồ: . Feedback: Use brainstorm handoff as the preferred behavior reference.. Recovery: Backfill recovery details before implementation if the handoff stays high level.

## Interaction Contract

- Buttons: Nút chuyển trạng thái nằm ở đầu form, máy chủ kiểm tra lại quyền và trạng thái | Thứ tự nút: nút chính trước, Huỷ sau (người dùng Windows)
- Modals: Chỉ dùng cho xác nhận hành động khó đảo ngược và Thay Đổi Vị Trí
- Notifications: Toast báo đã lưu; lỗi chặn thao tác hiện thành thông báo cố định trong form
- State model: empty, loading, error, success, disabled
- Contract note: State model: empty, loading, error, success, disabled

## Rejected Concepts

- Odoo Community + module CMMS (đề xuất ban đầu, người dùng không chọn): 
- Bản rút gọn chỉ P1: 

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
- Key effects: Subtle hover, row highlight, inline validation, low-drama transitions (120-180ms)

## Implementation Notes

- Content Hierarchy: Global filters | KPI strip | primary table or board | inspector pane | audit activity
- Block Interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Button Behaviors: Nút chuyển trạng thái nằm ở đầu form, máy chủ kiểm tra lại quyền và trạng thái | Thứ tự nút: nút chính trước, Huỷ sau (người dùng Windows)
- Modal Behaviors: Chỉ dùng cho xác nhận hành động khó đảo ngược và Thay Đổi Vị Trí
- Notification Behaviors: Toast báo đã lưu; lỗi chặn thao tác hiện thành thông báo cố định trong form
- Responsive Strategy: Ưu tiên máy tính; danh sách phiếu, form phiếu, gửi yêu cầu và nhập thông số dùng được ở bề ngang 375px
- Motion Guidelines: Use low motion and reserve transitions for table state, drawers, and confirmations.
- Ui Decisions: Dùng Tabler/Bootstrap 5, không build Node | Danh sách dày, form nhiều tab, thao tác theo trạng thái ở đầu form | Giao diện tiếng Việt, ngày dd-mm-yyyy, phân cách nghìn bằng dấu phẩy

## Accessibility And States

- Accessibility Constraints: Tương phản chữ 4.5:1 | Dùng được bằng bàn phím, thấy rõ focus | Trạng thái luôn có chữ, không chỉ dựa vào màu | Vùng bấm tối thiểu 24px, 44px trên điện thoại
- State Matrix: empty | loading | error | success | disabled

## Plan Acceptance Gates

- Confirm the primary user and the riskiest task path.
- Confirm navigation depth before detailing visuals.
- Choose one concept direction to carry into final UI spec: Command Center, Calm Analyst, Decision Desk.
- Lock button, modal, and notification behavior before visual polish.
- SC-001
- SC-002
- SC-003
- SC-004
