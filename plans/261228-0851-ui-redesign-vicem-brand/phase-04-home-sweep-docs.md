---
spec_id: phase-04-home-sweep-docs
status: completed
claimed_at: ""
docs_impact: minor
docs_synced_at: "2026-12-28T07:50:00Z"
acceptance_criteria:
  - "✅ Trang chủ hai cột, thứ tự ô người dùng xếp giữ nguyên"
  - "✅ SC-UI-3, SC-UI-4, SC-UI-5 đạt trên toàn app"
  - "✅ Tài liệu khớp giao diện mới"
---

# Phase 4: Trang chủ, soát toàn app, tài liệu

## Overview

FR-UI-7 và phần nghiệm thu chung.

## Requirements

- Từ 992px, các ô xếp theo cụm ba: ô 1 ở cột rộng, cao bằng hai ô; ô 2 và 3 ở cột hẹp; ô 4 bắt đầu cụm mới. Dưới 992px một cột.
- Thứ tự đọc và bấm Tab đúng thứ tự người dùng xếp. Không thêm thẻ KPI, không đổi cách ghim.
- Đầu trang: "Gửi yêu cầu" là nút chính nếu có quyền `repair_requests.add_repairrequest`; "Sắp xếp ô" là nút thường. Khi đang sắp xếp, "Xong" là nút chính và ẩn "Gửi yêu cầu".



<!-- AUTO-UI-SECTION-REQUIREMENTS-START -->
### UI Requirements Snapshot

- Selected concept: Hướng B, nhận diện ViCem
- Required surfaces: Bảng làm việc | Yêu cầu sửa chữa | Bảo trì | Tài sản | Quản lý sử dụng | Kho | Báo cáo | Cấu hình
- Critical flows: Bảng làm việc → Việc của tôi → phiếu | Menu → Phiếu công việc → tab → phiếu → nút chuyển trạng thái
- State model: empty | loading | error | success | disabled
- Trust signal: Queue state, selected record state, and audit state must stay in sync.
- Trust signal: Bulk and risky actions need clear confirmation and recovery.
- Trust signal: Degraded system state should use durable messaging, not transient toasts.
<!-- AUTO-UI-SECTION-REQUIREMENTS-END -->



## Architecture

Chỉ bằng CSS grid, không đổi `dashboard.py`: `.tiles { grid-template-columns: minmax(0, 1.7fr) minmax(0, 1fr) }`; `.tile:nth-child(3n+1) { grid-column: 1; grid-row: span 2 }`; ô còn lại ở cột 2.



<!-- AUTO-UI-SECTION-ARCHITECTURE-START -->
### UI Architecture Snapshot

- Block interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Modal behaviors: Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- Responsive strategy: Từ 992px menu cố định và hai cột; dưới 992px một cột; dưới 768px danh sách thành khối
- Architecture guardrail: Keep filters, queue, detail, and audit layers connected.
- Architecture guardrail: Model saved views and queue transitions before visual polish.
<!-- AUTO-UI-SECTION-ARCHITECTURE-END -->



## Related Code Files

- Sửa: `templates/core/home.html`, `static/css/dashboard.css`, `docs/design-guidelines.md`, `docs/user-guide.md`
- Sửa test: `tests/e2e/test_report_flow.py`; thêm `test_my_order_is_two_clicks_from_home` vào `tests/e2e/test_work_order_list_flow.py`

<!-- AUTO-UI-PHASE-START -->
## UI Implementation Contract

- Phase focus: `implementation`
- Source artifact: `plans\261228-0851-ui-redesign-vicem-brand\design\design-system\261228-0851-ui-redesign-vicem-brand\PLAN-READY-UI.md`
- Structured source: `plans\261228-0851-ui-redesign-vicem-brand\design\design-system\261228-0851-ui-redesign-vicem-brand\design-system.json`
- Domain Pack: operations
- Selected Concept: Hướng B, nhận diện ViCem
- Recommended Direction: Hướng B, nhận diện ViCem
- Concept Rationale: Người dùng chọn ngày 2026-12-28.
- Required Surfaces: Bảng làm việc | Yêu cầu sửa chữa | Bảo trì | Tài sản | Quản lý sử dụng | Kho | Báo cáo | Cấu hình
- Critical Flows: Bảng làm việc → Việc của tôi → phiếu | Menu → Phiếu công việc → tab → phiếu → nút chuyển trạng thái
- Block Interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Button Behaviors: Primary buttons advance the main task and stay closest to the active object. | Queue and approval actions should keep the selected record visible after success. | Secondary buttons preserve context and avoid competing with the main action. | Destructive buttons require high-contrast labeling and consequence text.
- Modal Behaviors: Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- Notification Behaviors: Inline validation appears before toasts for form or input problems. | Success toasts confirm completion and never carry the only next step. | Persistent banners are reserved for degraded system state, compliance, or queue-wide risk.
- Responsive Strategy: Từ 992px menu cố định và hai cột; dưới 992px một cột; dưới 768px danh sách thành khối
- Motion Guidelines: Use low motion and reserve transitions for table state, drawers, and confirmations.
- Trust Signals: Queue state, selected record state, and audit state must stay in sync. | Bulk and risky actions need clear confirmation and recovery. | Degraded system state should use durable messaging, not transient toasts.
- Implementation Hints: Update queue and summary state immediately after record actions. | Preserve rollback or escalation paths after risky changes.
- Concept Drift To Avoid: A, tinh chỉnh bản hiện tại | C, menu ngang
- Domain Success Checks: Users can triage without losing context. | Audit state survives queue transitions. | Risky actions remain recoverable after confirmation.
<!-- AUTO-UI-PHASE-END -->



## Implementation Steps

1. Làm trang chủ; thử với 1, 2, 3, 4 và 12 ô, đủ ba cách hiện (danh sách, số đếm, biểu đồ).
2. Thêm e2e SC-UI-4: bấm "Việc của tôi" ở trang chủ, bấm mã phiếu, tới đúng `/work-orders/<pk>/`. Người dùng thử là nhân viên bảo trì có phiếu được giao.
3. So ảnh `test-results-before/` với `test-results/` ở mọi trang, hai bề ngang. Tìm: chữ tràn, nút lệch, màu xanh cũ còn sót, hai nút chính cùng lúc.
4. Chạy `/web-design-guidelines` trên các màn hình đổi bố cục; sửa lỗi mức cao.
5. `docs/design-guidelines.md`: cập nhật Token, Khung (menu gập), Danh sách (tab, bảng hai dòng, ô lọc hiện sẵn), Form phiếu (tiến trình, hai cột), mục Đã loại (A, C).
6. `docs/user-guide.md`:
   - "Phiếu giao cho bạn nằm ở **Bảo trì → Của tôi**" → ô **Việc của tôi** ở Bảng làm việc, hoặc **Bảo trì → Phiếu công việc**, tab **Của tôi**.
   - Danh sách: tab, menu **Xuất, nhập**, khoảng ngày của phiếu nằm trong **Bộ lọc và nhóm**.
   - Nhập thông số: **Nhập CSV** nay ở menu **Xuất, nhập**.
   - Trao đổi: ở phiếu nằm bên phải; trang khác vẫn ở cuối.
7. Chạy `bash scripts/check.sh` và toàn bộ e2e, rồi `/quality`, `/code-review`.
8. Báo kết quả và **hỏi trước khi triển khai**. Không có migration nên lùi bản chỉ cần `scripts/rollback.sh`.



<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-START -->
### UI Execution Checklist

- [ ] Implement required surfaces: Bảng làm việc | Yêu cầu sửa chữa | Bảo trì | Tài sản | Quản lý sử dụng | Kho | Báo cáo | Cấu hình
- [ ] Wire critical flows: Bảng làm việc → Việc của tôi → phiếu | Menu → Phiếu công việc → tab → phiếu → nút chuyển trạng thái
- [ ] Apply block interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- [ ] Implement responsive strategy: Từ 992px menu cố định và hai cột; dưới 992px một cột; dưới 768px danh sách thành khối
- [ ] Cover accessibility constraints: Tương phản chữ 4.5:1 | Focus trong menu tối dùng #F0D99A | axe không có serious/critical
- [ ] Implement domain behavior: Update queue and summary state immediately after record actions.
- [ ] Implement domain behavior: Preserve rollback or escalation paths after risky changes.
- [ ] Avoid concept drift toward: A, tinh chỉnh bản hiện tại | C, menu ngang
<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-END -->



## Success Criteria

- [x] SC-UI-1 đến SC-UI-6 đều có bằng chứng chạy.
- [x] Không trang nào cuộn ngang ở 375px.
- [x] Không còn câu nào trong `user-guide.md` chỉ tới mục menu đã bỏ.



<!-- AUTO-UI-SECTION-SUCCESS-CRITERIA-START -->
### UI Success Checks

- Accessibility constraints: Tương phản chữ 4.5:1 | Focus trong menu tối dùng #F0D99A | axe không có serious/critical
- State matrix: empty | loading | error | success | disabled
- Plan acceptance gates: Confirm the primary user and the riskiest task path. | Confirm navigation depth before detailing visuals. | Choose one concept direction to carry into final UI spec: Command Center, Calm Analyst, Decision Desk. | Lock button, modal, and notification behavior before visual polish. | SC-UI-1 | SC-UI-2 | SC-UI-3 | SC-UI-4 | SC-UI-5 | SC-UI-6
- Domain success check: Users can triage without losing context.
- Domain success check: Audit state survives queue transitions.
- Domain success check: Risky actions remain recoverable after confirmation.
<!-- AUTO-UI-SECTION-SUCCESS-CRITERIA-END -->



## Risk Assessment

| Rủi ro | Cách giảm |
|---|---|
| Ô số đếm rơi vào cột rộng thì trống nhiều | Người dùng tự đổi thứ tự được; không thêm quy tắc |
| Người dùng quen menu cũ không tìm thấy "Của tôi" | Hướng dẫn cập nhật cùng bản này; ô "Việc của tôi" đã ghim sẵn |

## Security Considerations

Nút "Gửi yêu cầu" chỉ ẩn hiện theo quyền; view tạo yêu cầu vẫn tự kiểm.
