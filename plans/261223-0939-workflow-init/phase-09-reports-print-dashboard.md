---
spec_id: phase-09-reports-print-dashboard
status: completed
claimed_at: ""
tags: [backend, frontend]
acceptance_criteria:
  - "SC-004: M1 đến M5 đủ mọi trường của mẫu gốc, có danh sách đối chiếu từng trường"
  - "FR-062: báo cáo tuổi thọ chạy được với tài sản thiếu ngày"
  - "FR-073: người dùng tự ghim và sắp xếp bảng làm việc"
---

# Phase 9: Báo cáo, in, bảng làm việc

## Overview
Báo cáo Excel, phiếu in PDF và trang chủ cá nhân.

## Requirements
Mẫu gốc: `discovery/site/report-templates/`.

| Mẫu | File gốc | Ra | Nội dung |
|---|---|---|---|
| M1 Phiếu thực hiện bảo trì | `report_work_order.odt` | PDF | thông tin phiếu, công việc, vật tư, kết quả, 3 ô ký |
| M2 Phiếu bảo dưỡng định kỳ | `report_wizard_merge_work_orders.ods` | Excel | một phiếu định kỳ + nhiều phiếu đột xuất cùng tài sản, vật tư gộp |
| M3 Chưa hoàn thành | `work_orders_by_date_inc.ods` | Excel | 12 cột + tổng |
| M4 Danh sách công việc | `work_orders_by_date_all.ods` | Excel | 18 cột + tổng + ô ký |
| M5 Đã hoàn thành | `work_orders_by_date.ods` | Excel | 13 cột + tổng |
| Tuổi thọ thiết bị | `equipment_time_duration.ods` | Excel | lọc theo tài sản cha, khoảng tuổi thọ (năm) |

- Lọc M3–M5: từ ngày, đến ngày, trạng thái (bắt buộc), tài sản **kèm cả nhánh con** ⚠️, người giải quyết, loại bảo trì. M3 chỉ cho trạng thái ngoài 7, 8; M5 chỉ 7, 8.
- Ngày dùng để lọc: M5 theo kết thúc thực tế, M3 và M4 theo bắt đầu dự kiến ⚠️. Mẫu gốc không ghi rõ, đối chiếu khi chạy song song. Người dùng duyệt cách lọc này 24/12/2026.



























<!-- AUTO-UI-SECTION-REQUIREMENTS-START -->
### UI Requirements Snapshot

- Selected concept: Tự viết web app
- Required surfaces: Bảng làm việc | Tài sản | Bảo trì | Thông số | Báo cáo | Cấu hình
- Critical flows: Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng | Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số | Nhập thông số → cập nhật lịch sử và biểu đồ
- State model: empty | loading | error | success | disabled
- Trust signal: Queue state, selected record state, and audit state must stay in sync.
- Trust signal: Bulk and risky actions need clear confirmation and recovery.
- Trust signal: Degraded system state should use durable messaging, not transient toasts.
<!-- AUTO-UI-SECTION-REQUIREMENTS-END -->



























## Architecture
- `apps/reports/definitions.py`: mỗi báo cáo gồm form lọc, hàm lấy dòng (qua `visible_to`), danh sách cột. Một bộ ghi Excel dùng chung, thêm đầu trang (tên mẫu, ký hiệu, lần ban hành, từ/đến ngày), dòng tổng, ô ký.
- M1: template HTML + WeasyPrint, A4, font chép kèm; `url_fetcher` chỉ cho file tĩnh và ảnh của phiếu, chặn mọi địa chỉ mạng.
- Xem trước trên màn hình trước khi xuất, dùng khung danh sách.
- Bảng làm việc: các ô là `SavedFilter` được ghim, hiện dạng danh sách rút gọn, số đếm hoặc biểu đồ. Mặc định: Việc của tôi, Quá hạn, Chờ tôi duyệt (15, 9 khi có quyền tương ứng).



























<!-- AUTO-UI-SECTION-ARCHITECTURE-START -->
### UI Architecture Snapshot

- Block interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Modal behaviors: Chỉ dùng cho xác nhận hành động khó đảo ngược và Thay Đổi Vị Trí
- Responsive strategy: Ưu tiên máy tính; danh sách phiếu, form phiếu, gửi yêu cầu và nhập thông số dùng được ở bề ngang 375px
- Architecture guardrail: Keep filters, queue, detail, and audit layers connected.
- Architecture guardrail: Model saved views and queue transitions before visual polish.
<!-- AUTO-UI-SECTION-ARCHITECTURE-END -->



























<!-- AUTO-UI-PHASE-START -->
## UI Implementation Contract

- Phase focus: `implementation`
- Source artifact: `plans\261223-0939-workflow-init\design\design-system\261223-0939-workflow-init\PLAN-READY-UI.md`
- Structured source: `plans\261223-0939-workflow-init\design\design-system\261223-0939-workflow-init\design-system.json`
- Domain Pack: operations
- Selected Concept: Tự viết web app
- Recommended Direction: Tự viết web app
- Concept Rationale: Người dùng chọn ngày 2026-12-23.
- Required Surfaces: Bảng làm việc | Tài sản | Bảo trì | Thông số | Báo cáo | Cấu hình
- Critical Flows: Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng | Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số | Nhập thông số → cập nhật lịch sử và biểu đồ
- Block Interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Button Behaviors: Nút chuyển trạng thái nằm ở đầu form, máy chủ kiểm tra lại quyền và trạng thái | Thứ tự nút: nút chính trước, Huỷ sau (người dùng Windows)
- Modal Behaviors: Chỉ dùng cho xác nhận hành động khó đảo ngược và Thay Đổi Vị Trí
- Notification Behaviors: Toast báo đã lưu; lỗi chặn thao tác hiện thành thông báo cố định trong form
- Responsive Strategy: Ưu tiên máy tính; danh sách phiếu, form phiếu, gửi yêu cầu và nhập thông số dùng được ở bề ngang 375px
- Motion Guidelines: Use low motion and reserve transitions for table state, drawers, and confirmations.
- Trust Signals: Queue state, selected record state, and audit state must stay in sync. | Bulk and risky actions need clear confirmation and recovery. | Degraded system state should use durable messaging, not transient toasts.
- Implementation Hints: Update queue and summary state immediately after record actions. | Preserve rollback or escalation paths after risky changes.
- Concept Drift To Avoid: Odoo Community + module CMMS (đề xuất ban đầu, người dùng không chọn) | Bản rút gọn chỉ P1
- Domain Success Checks: Users can triage without losing context. | Audit state survives queue transitions. | Risky actions remain recoverable after confirmation.
<!-- AUTO-UI-PHASE-END -->


























## Implementation Steps
1. Lập `reports/report-field-checklist.md`: từng trường của từng mẫu gốc, đánh dấu nguồn dữ liệu mới.
2. Bộ ghi Excel chung, M3, M4, M5 + form lọc + xem trước.
3. M2: từ phiếu, chọn thêm các phiếu đột xuất cùng tài sản, chưa ở 7, 8 [M].
4. M1 PDF; nút in ẩn theo `reference-rules.md` mục 3.
5. Tuổi thọ thiết bị: tài sản thiếu ngày thì ô trống, không lỗi; mặc định bỏ khỏi khoảng lọc tuổi thọ và ghi rõ số bị bỏ.
6. Bảng làm việc: ghim từ mọi danh sách, đổi thứ tự bằng nút lên/xuống, bỏ ghim.
7. Menu Báo cáo, quyền xem theo vai trò bảo trì; mọi xuất file ghi nhật ký người xuất.



























<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-START -->
### UI Execution Checklist

- [ ] Implement required surfaces: Bảng làm việc | Tài sản | Bảo trì | Thông số | Báo cáo | Cấu hình
- [ ] Wire critical flows: Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng | Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số | Nhập thông số → cập nhật lịch sử và biểu đồ
- [ ] Apply block interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- [ ] Implement responsive strategy: Ưu tiên máy tính; danh sách phiếu, form phiếu, gửi yêu cầu và nhập thông số dùng được ở bề ngang 375px
- [ ] Cover accessibility constraints: Tương phản chữ 4.5:1 | Dùng được bằng bàn phím, thấy rõ focus | Trạng thái luôn có chữ, không chỉ dựa vào màu | Vùng bấm tối thiểu 24px, 44px trên điện thoại
- [ ] Implement domain behavior: Update queue and summary state immediately after record actions.
- [ ] Implement domain behavior: Preserve rollback or escalation paths after risky changes.
- [ ] Avoid concept drift toward: Odoo Community + module CMMS (đề xuất ban đầu, người dùng không chọn) | Bản rút gọn chỉ P1
<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-END -->



























## Nối từ phase 3
- Thêm `SavedFilter.is_pinned` để ghim bộ lọc ra Bảng làm việc.

## Success Criteria
- [x] `test_report_columns_match_template` cho M2–M5; danh sách đối chiếu không còn ô trống.
- [x] `test_m1_contains_all_fields` (trích chữ từ PDF) và xem bằng mắt bản in có "Ưỡng, Nghiệm, Quỹ".
- [x] `test_totals_equal_sum_of_rows`, `test_report_respects_site`.
- [x] `test_pin_order_unpin` (FR-073); ô ghim chạy theo phạm vi người xem.
- [x] `test_m2_candidates_exclude_closed`.
- [x] `test_lifetime_report_with_missing_dates` (site cũ trả lỗi 500).
- [x] M4 cho 3.000 phiếu dưới 10 giây.



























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
- M2, M3, M5 chưa từng chạy thử trên site cũ: đủ cột theo mẫu, cách lọc cần người dùng xác nhận.
- Hai file mẫu gần giống M2 (`report_work_order_periodic.ods`): dùng file có ký hiệu M2; file kia không gắn ký hiệu nên không dựng, hỏi khi nghiệm thu.
