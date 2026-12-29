---
spec_id: phase-04-work-orders
status: completed
claimed_at: ""
tags: [backend, frontend, critical]
acceptance_criteria:
  - "FR-030 đến FR-038 và FR-072 có test đạt; FR-037 gắn dòng công việc vào phiếu đúng"
  - "Mọi cặp trạng thái và hành động của bảng chuyển trạng thái đều có test, cả cặp không cho phép"
  - "Có biên bản chốt phần form phiếu của ADR-001, do người dùng xác nhận"
---

# Phase 4: Phiếu công việc

## Overview
Trung tâm của hệ thống. Phần danh sách đã chốt ở phase 3; cuối phase này chốt phần form.

## Requirements
- Chuyển trạng thái, quyền, khoá trường đúng `reference-rules.md` mục 2, 3; kiểm ở máy chủ, giao diện chỉ phản ánh.
- FR-030: `WO` + 2 số năm + 5 số chạy liên tục, không quay về 1 khi sang năm. Bộ đếm sau khi chuyển dữ liệu bắt đầu trên số lớn nhất của site cũ.
- FR-034: giờ thực tế, giờ dừng máy theo đơn vị trong cấu hình chung. Thời gian dự kiến = kết thúc − bắt đầu dự kiến [T: 24 giờ].
- FR-035: chi phí dự kiến = SL × giá; thực tế = SL thực tế × giá. Chi phí khác có đơn giá riêng cho từng phần.
- FR-038: không trừ tồn kho.



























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
# apps/workorders/transitions.py
@dataclass(frozen=True)
class Transition: key: str; label: str; sources: frozenset[int]; target: int; perm: str; confirm: str | None
TRANSITIONS: dict[str, Transition]
def available(wo: WorkOrder, user: User) -> list[Transition]
def apply(wo: WorkOrder, key: str, *, by: User) -> WorkOrder
# apps/workorders/field_locks.py
def locked_fields(status_code: int) -> frozenset[str]
# apps/workorders/services.py
def create_work_order(*, asset: Asset, name: str, status: int, by: User | None, **fields) -> WorkOrder
def update_tasks_from_groups(wo: WorkOrder, *, by: User) -> int
```
- `apply` khoá dòng bằng `select_for_update`, kiểm lại trạng thái và quyền, chạy việc kèm theo trong cùng transaction, ghi `ChangeLog`.
- Phase 6 nối việc kèm theo của yêu cầu sửa chữa qua `on_leave_closed(wo)` và `on_closed(wo)` gọi thẳng, không dùng signal.
- **Thứ tự khoá** chung toàn hệ thống: cây tài sản → thông số (theo id) → luật (theo id) → yêu cầu → phiếu → bộ đếm phiếu. Bộ đếm luôn khoá sau cùng.
- Số phiếu: `UPDATE core_documentcounter SET last_value = last_value + 1 ... RETURNING`, chạy sau khi mọi kiểm tra đã qua.
- Hai người cùng sửa: form mang `updated_at`; khác thì báo "Phiếu vừa được người khác sửa", giữ dữ liệu đang nhập.



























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
1. Bảng chuyển trạng thái, bảng khoá trường, dịch vụ `apply`. Viết test theo bảng trước.
2. `create_work_order` và cấp số.
3. Form nhiều tab; trường khoá hiện dạng chữ; máy chủ bỏ qua giá trị gửi lên cho trường khoá.
4. Dòng công việc, vật tư, chi phí: sửa tại chỗ bằng HTMX; chọn công việc hoặc vật tư thì điền sẵn mô tả, phương thức, giờ, ĐVT, giá; tổng cập nhật ngay.
5. "Cập nhật công việc chi tiết": sinh dòng từ nhóm công việc, gắn vào phiếu, bấm lại không tạo trùng công việc đã có.
6. Kiểm ngày (KB-01) ở form và ràng buộc DB; bắt buộc trường dừng máy khi bật tự động liên kết.
7. `DowntimeHistory`: tạo khi đóng, vô hiệu khi rời trạng thái đóng, đóng lại thì cập nhật dòng cũ (KB-02). Màn hình Lịch sử dừng máy: danh sách, biểu đồ, mặc định ẩn dòng vô hiệu.
8. Email (FR-072): hàm `notify_work_order` + nút "Gửi email thông báo"; tắt trong cấu hình chung thì không gửi và nút báo đang tắt. Gửi sau commit, lỗi SMTP không làm hỏng thao tác.
9. Danh sách phụ: Phân tích công việc nhân viên, Phân tích vật tư (dùng khung phase 3).
10. Bật kéo thả kanban: cột đích không hợp lệ hoặc thiếu quyền thì thẻ quay về và báo lý do.
11. **Điểm dừng ADR-001**: đối chiếu form nhiều tab, sửa dòng con tại chỗ, kéo thả kanban với đặc tả; bổ sung `reports/adr-001-checkpoint.md`, trình người dùng.



























<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-START -->
### UI Validation Checklist

- [ ] Exercise critical flows: Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng | Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số | Nhập thông số → cập nhật lịch sử và biểu đồ
- [ ] Verify accessibility constraints: Tương phản chữ 4.5:1 | Dùng được bằng bàn phím, thấy rõ focus | Trạng thái luôn có chữ, không chỉ dựa vào màu | Vùng bấm tối thiểu 24px, 44px trên điện thoại
- [ ] Validate state matrix coverage: empty | loading | error | success | disabled
- [ ] Verify domain outcome: Users can triage without losing context.
- [ ] Verify domain outcome: Audit state survives queue transitions.
- [ ] Verify domain outcome: Risky actions remain recoverable after confirmation.
<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-END -->



























## Nối từ phase 2
- `related_assets` và mọi M2M có phạm vi phải lưu bằng `replace_visible` (`apps/assets/fields.py`). `save_m2m` mặc định xoá mất liên kết mà người sửa không thấy.

## Nối từ phase 3
- `DocumentCounter`, `next_number`, `create_work_order` đã có; form phiếu dùng lại, không viết hàm tạo thứ hai.
- `templates/workorders/detail.html` đang chỉ đọc, thay bằng form; giữ `{% chatter object %}` ở cuối.
- Thêm `WorkOrder.image`. Thêm SortableJS và bật kéo thả kanban; mỗi thẻ có menu chuyển trạng thái cho bàn phím.
- Sửa phiếu và chuyển trạng thái phải gọi `record_changes`.
- **Người nghiệm thu (người dùng chốt 2026-12-24):** chỉ chọn được người cùng Site và người được xem mọi Site. Giới hạn trong `WorkOrderDraftForm.__init__` để form phiếu và nhập CSV cùng theo; hiện form còn nhận mọi tài khoản đang hoạt động nên dò được tên đăng nhập qua nhập CSV.
- **Dự án của Site cha (người dùng chốt 2026-12-24):** phiếu của Site con được gắn dự án của Site cha, người ở Site con thấy tên dự án đó. Giữ `check_project` như hiện tại, ghi rõ điều này trong docstring.

## Success Criteria
- [x] `test_transition_matrix`: 15 trạng thái × mọi hành động, đúng đích hoặc bị từ chối; thiếu quyền nhận 403.
- [x] `test_field_locks_matrix`: gửi giá trị cho trường khoá, DB không đổi.
- [x] `test_code_continues_across_year`, `test_concurrent_creation_unique_codes` (hai kết nối thật).
- [x] `test_request_close_requires_actual_dates`, `test_end_before_start_rejected`.
- [x] `test_close_reopen_close_single_downtime_row`.
- [x] `test_update_tasks_from_groups_attaches_and_is_repeatable` (FR-037).
- [x] `test_email_disabled_by_default`, `test_smtp_failure_keeps_transition` (FR-072).
- [x] `test_related_asset_moved_to_other_site_is_hidden`.
- [x] `test_approver_limited_to_site_members`: form và nhập CSV từ chối người ngoài Site, báo lỗi giống hệt tên không tồn tại; nhận người được xem mọi Site.
- [x] `test_child_site_order_accepts_parent_site_project`.
- [x] `test_costs_match_legacy_sample`: vật tư 200,000/300,000, chi phí khác 500,000/450,000, tổng 700,000/750,000 như bản thử trên site cũ.
- [x] E2E: tạo phiếu → kiểm tra → mở → thực hiện → gửi đóng → từ chối → làm lại → đóng.
- [x] Người dùng xác nhận biên bản điểm dừng.



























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
- Quy tắc ẩn ở máy chủ cũ không lộ trong metadata: các dòng ⚠️ gom ở `reference-rules.md` mục 6, sửa ở một chỗ.
- Bảng khoá trường dài, dễ sai: khai báo dữ liệu một chỗ, test sinh từ đúng bảng trong tài liệu.
