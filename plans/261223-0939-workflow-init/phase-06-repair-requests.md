---
spec_id: phase-06-repair-requests
status: completed
claimed_at: ""
tags: [backend, frontend]
acceptance_criteria:
  - "✅ FR-020 đến FR-024 có test đạt"
  - "✅ Nhân viên sản xuất gửi được yêu cầu trên điện thoại 375px"
---

# Phase 6: Yêu cầu sửa chữa

## Overview
Người dùng báo bất thường; bảo trì xem xét rồi tạo phiếu. Hai bên liên kết và đồng bộ trạng thái.

## Requirements
- Trạng thái: `draft → new → requested → closed`; từ `new` có Huỷ (`canceled`) hoặc Trở về nháp. `inprogress` chỉ giữ để nhận dữ liệu cũ, không có nút.
- Bắt buộc: tài sản, tên, ngày phát sinh, người phát hiện, loại lỗi, nội dung bất thường.
- Khoá trường: chỉ sửa ở `draft`: tài sản, tên, mã, ngày phát sinh, người phát hiện, nội dung. Sửa ở `draft` và `new`: các trường còn lại. Từ `requested` trở đi khoá hết.
- Nhập vật tư cần quyền `wor_enter_parts`.



























<!-- AUTO-UI-SECTION-REQUIREMENTS-START -->
### UI Requirements Snapshot

- Critical flows: Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng | Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số | Nhập thông số → cập nhật lịch sử và biểu đồ
- State model: empty | loading | error | success | disabled
- Selected concept: Tự viết web app
- Trust signal: Queue state, selected record state, and audit state must stay in sync.
- Trust signal: Bulk and risky actions need clear confirmation and recovery.
- Trust signal: Degraded system state should use durable messaging, not transient toasts.
<!-- AUTO-UI-SECTION-REQUIREMENTS-END -->



























## Architecture
```python
# apps/repair_requests/services.py
def submit(req, *, by) -> None            # draft → new
def back_to_draft(req, *, by) -> None     # new → draft
def cancel(req, *, by) -> None            # new → canceled
def create_work_order_from(req, *, by) -> WorkOrder   # new → requested
def sync_from_work_order(wo: WorkOrder) -> None       # phase 4 gọi khi vào/rời 7, 8
```
Chép sang phiếu trạng thái 2, loại Đột xuất:

| Yêu cầu | Phiếu |
|---|---|
| tên, tài sản, tài sản liên quan, ưu tiên, loại lỗi, người giải quyết | cùng tên |
| ngày bắt đầu/kết thúc dự kiến | ngày dự kiến |
| dừng máy từ/đến | dừng máy từ/đến |
| nội dung bất thường / hướng dẫn | Tổng quan / Hướng dẫn công việc |
| vật tư (SL, giá, ĐVT) | vật tư dự kiến |



























<!-- AUTO-UI-SECTION-ARCHITECTURE-START -->
### UI Architecture Snapshot

- Notification behaviors: Toast báo đã lưu; lỗi chặn thao tác hiện thành thông báo cố định trong form
- Responsive strategy: Ưu tiên máy tính; danh sách phiếu, form phiếu, gửi yêu cầu và nhập thông số dùng được ở bề ngang 375px
- Architecture guardrail: Keep filters, queue, detail, and audit layers connected.
- Architecture guardrail: Model saved views and queue transitions before visual polish.
<!-- AUTO-UI-SECTION-ARCHITECTURE-END -->



























<!-- AUTO-UI-PHASE-START -->
## UI Implementation Contract

- Phase focus: `quality`
- Source artifact: `plans\261223-0939-workflow-init\design\design-system\261223-0939-workflow-init\PLAN-READY-UI.md`
- Structured source: `plans\261223-0939-workflow-init\design\design-system\261223-0939-workflow-init\design-system.json`
- Domain Pack: operations
- Selected Concept: Tự viết web app
- Critical Flows: Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng | Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số | Nhập thông số → cập nhật lịch sử và biểu đồ
- State Model: empty | loading | error | success | disabled
- Accessibility Constraints: Tương phản chữ 4.5:1 | Dùng được bằng bàn phím, thấy rõ focus | Trạng thái luôn có chữ, không chỉ dựa vào màu | Vùng bấm tối thiểu 24px, 44px trên điện thoại
- State Matrix: empty | loading | error | success | disabled
- Notification Behaviors: Toast báo đã lưu; lỗi chặn thao tác hiện thành thông báo cố định trong form
- Trust Signals: Queue state, selected record state, and audit state must stay in sync. | Bulk and risky actions need clear confirmation and recovery. | Degraded system state should use durable messaging, not transient toasts.
- Domain Success Checks: Users can triage without losing context. | Audit state survives queue transitions. | Risky actions remain recoverable after confirmation.
- Plan Acceptance Gates: Confirm the primary user and the riskiest task path. | Confirm navigation depth before detailing visuals. | Choose one concept direction to carry into final UI spec: Command Center, Calm Analyst, Decision Desk. | Lock button, modal, and notification behavior before visual polish. | SC-001 | SC-002 | SC-003 | SC-004
<!-- AUTO-UI-PHASE-END -->


























## Implementation Steps
1. Migration thêm `WorkOrder.repair_request`; model, dịch vụ, khoá trường, quyền: Gửi mở cho mọi vai trò bảo trì; Giải quyết (tạo phiếu, huỷ, nhập người giải quyết) cho Nhân viên bảo trì trở lên ⚠️ (site cũ ẩn menu Giải quyết với Khách).
2. Hai màn hình: "Gửi yêu cầu" (form ngắn, người phát hiện điền sẵn theo tài khoản, đính ảnh từ điện thoại) và "Giải quyết yêu cầu" (đủ trường).
3. Danh sách, biểu đồ theo ngày phát sinh, 5 kiểu nhóm.
4. `create_work_order_from` khoá dòng yêu cầu, chỉ tạo khi đang `new`; bấm hai lần chỉ ra một phiếu.
5. Nối `sync_from_work_order` vào `apply` của phase 4.
6. Trao đổi, theo dõi, đính kèm, email (tắt mặc định).



























<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-START -->
### UI Validation Checklist

- [ ] Exercise critical flows: Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng | Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số | Nhập thông số → cập nhật lịch sử và biểu đồ
- [ ] Verify accessibility constraints: Tương phản chữ 4.5:1 | Dùng được bằng bàn phím, thấy rõ focus | Trạng thái luôn có chữ, không chỉ dựa vào màu | Vùng bấm tối thiểu 24px, 44px trên điện thoại
- [ ] Validate state matrix coverage: empty | loading | error | success | disabled
- [ ] Verify domain outcome: Users can triage without losing context.
- [ ] Verify domain outcome: Audit state survives queue transitions.
- [ ] Verify domain outcome: Risky actions remain recoverable after confirmation.
<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-END -->



























## Success Criteria
- [x] `test_copy_to_work_order` kiểm từng dòng bảng chép; mẫu so với WO2605151 của bản thử.
- [x] `test_double_click_creates_one_work_order` (hai kết nối).
- [x] `test_close_syncs_and_reopen_reverts`: đóng → `closed`; mở lại, trở về nháp → `requested`.
- [x] `test_bypass_closes_request`.
- [x] `test_required_fields`, `test_locks_by_state`.
- [x] E2E 375px: gửi yêu cầu kèm ảnh, không cuộn ngang; test cách ly Site đạt.



























<!-- AUTO-UI-SECTION-SUCCESS-CRITERIA-START -->
### UI Success Checks

- Accessibility constraints: Tương phản chữ 4.5:1 | Dùng được bằng bàn phím, thấy rõ focus | Trạng thái luôn có chữ, không chỉ dựa vào màu | Vùng bấm tối thiểu 24px, 44px trên điện thoại
- State matrix: empty | loading | error | success | disabled
- Plan acceptance gates: Confirm the primary user and the riskiest task path. | Confirm navigation depth before detailing visuals. | Choose one concept direction to carry into final UI spec: Command Center, Calm Analyst, Decision Desk. | Lock button, modal, and notification behavior before visual polish. | SC-001 | SC-002 | SC-003 | SC-004
- Domain success check: Users can triage without losing context.
- Domain success check: Audit state survives queue transitions.
- Domain success check: Risky actions remain recoverable after confirmation.
<!-- AUTO-UI-SECTION-SUCCESS-CRITERIA-END -->



























## Risk Assessment
- Huỷ phiếu thì đóng yêu cầu (bạn chốt 23/12/2026): nằm ở một hàm `sync_from_work_order`.
- Người gửi không có hồ sơ nhân viên: ô người phát hiện để trống, bắt chọn, không báo lỗi hệ thống.
