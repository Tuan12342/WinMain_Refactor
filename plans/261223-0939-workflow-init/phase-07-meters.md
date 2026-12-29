---
spec_id: phase-07-meters
status: completed
claimed_at: ""
tags: [backend, frontend]
acceptance_criteria:
  - "✅ FR-050, FR-051 có test đạt"
  - "✅ Có một điểm vào duy nhất cho mọi lần đọc để phase 8 nối sinh phiếu"
---

# Phase 7: Thông số vận hành

## Overview
Thông số gắn tài sản, nhập nhanh giá trị, lịch sử và hai biểu đồ.

## Requirements
- "Cập nhật nhanh" thêm một dòng lịch sử, rồi cập nhật giá trị cuối, giá trị trước, thời điểm, chênh lệch.
- Thứ tự theo **lúc nhập**, không theo ngày đọc: bản thử trên site cũ nhập ngày đọc sớm hơn vẫn thành giá trị cuối [T].
- Quyền nhập: `meter_entry` hoặc Nhân viên tài sản.



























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
# apps/meters/services.py
def record_reading(meter: Meter, *, value: Decimal, read_at: datetime, notes: str, by: User) -> MeterReading
```
- Khoá dòng `Meter`, ghi `MeterReading`, cập nhật Meter trong một transaction. Mọi đường nhập (nhanh, từ lịch sử, CSV) đều qua hàm này. Phase 8 gọi luật thông số ở cuối hàm.
- Sửa hoặc xoá lần đọc: chỉ `meter_entry`; tính lại chênh lệch các dòng sau và giá trị cuối; không sinh lại phiếu.
- Dữ liệu biểu đồ: endpoint JSON theo thông số + khoảng ngày, tối đa 5.000 điểm.



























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
1. Model, dịch vụ, quyền; migration thêm `WorkOrder.source_reading`; nối tab Thông số vào form tài sản.
2. Danh sách thông số (9 cột của site cũ, 4 kiểu nhóm), form có khối cập nhật nhanh; nhập liên tiếp nhiều thông số của một tài sản trên một màn hình.
3. Lịch sử thông số: danh sách, bộ lọc "trong ngày", nhóm theo thông số, ngày, người dùng.
4. Biểu đồ 1: đường theo thời gian của một thông số. Biểu đồ 2: nhiều thông số trên một trục thời gian; bộ lọc lưu sẵn theo cụm máy dùng `SavedFilter`. Vẽ đường ngưỡng khi phase 8 có luật.
5. Kèm bảng số liệu dưới biểu đồ cho người dùng bàn phím và trình đọc màn hình.
6. Nhập CSV lần đọc: thông số, ngày, giá trị, ghi chú. Khoá trước mọi thông số trong file theo thứ tự id rồi mới ghi, tránh khoá chéo với người đang nhập tay.



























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
- [x] `test_readings_match_legacy_sequence`: 50, 95, 120, 210, 310, 320 cho chênh lệch 0, 45, 25, 90, 100, 10 (dòng đầu chênh lệch 0).
- [x] `test_backdated_reading_becomes_last`, `test_disabled_meter_rejects_reading`.
- [x] `test_edit_reading_recomputes_following`.
- [x] Biểu đồ 2.400 điểm hiện dưới 1 giây; test cách ly Site đạt cho cả endpoint JSON.



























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
- Ngày đọc lùi làm biểu đồ và "giá trị cuối" lệch nhau: giữ như site cũ, form cảnh báo khi ngày đọc sớm hơn lần trước.
- Trường "Cho phép" của site cũ là chữ tự do: đổi thành đúng/sai, giá trị lạ xử lý ở phase 11.
