---
spec_id: phase-05-complete-close-print
status: pending
tags: [ui, frontend]
acceptance_criteria:
  - "Tích xong một việc: phiếu sang Chờ duyệt đóng, có ngày thực tế, nhật ký đủ bước"
  - "Đóng 10 việc tối đa 12 lần bấm; duyệt 10 việc 2 lần bấm (SC-WK-2)"
  - "Việc không đóng được nêu lý do, các việc khác vẫn đóng"
  - "In cả tuần ra A4 ngang; tuần 10 việc vừa một trang"
  - "M3, M5 đếm đúng phiếu tuần (SC-WK-3); 375px tích xong được (SC-WK-4)"
---

# Phase 5: Tích xong, đóng loạt, in, tài liệu

## Overview

FR-WK-8, 9, 10, rồi soát toàn luồng và chuẩn bị chạy thử một xưởng.

## Key Insights

- Đường đi dùng nguyên bảng chuyển trạng thái: `start` (1, 12, 13, 14 → 6), `request_close` (6 → 9), `close` (9 → 7), `refuse_close` (9 → 14). Bước kiểm tra trước khi đóng (16) không nằm trên đường này, nên không phải bỏ gì.
- Ngày thực tế bị khoá ở 14 nhưng mở ở 6: chạy `start` trước, ghi ngày, rồi `request_close`.
- `apply` gửi email mỗi lần chuyển. Đóng 10 việc trong một yêu cầu web sẽ gửi 10 lượt thư nối tiếp.

## Requirements

- **Tích xong**: ngày thực tế, "Kết quả, nguyên nhân" (không bắt buộc, vào `completion_notes`). Ngày lấy sẵn là ngày làm nếu không ở tương lai, ngược lại là hôm nay; không nhận ngày tương lai. Ghi `actual_start` và `actual_end` cùng 00:00 ngày đó: chỉ biết ngày, không bịa giờ.
- Tích được ở trạng thái 1, 6, 12, 13, 14. Phiếu đã có sẵn ngày thực tế thì giữ ngày bắt đầu nếu nó sớm hơn.
- Tích nhầm: người nghiệm thu từ chối để trả về; câu này có trong hướng dẫn.
- **Đóng loạt**: ô chọn ở dòng đang chờ đóng, có "Chọn tất cả". Mỗi phiếu một transaction. Kết quả: "Đã đóng 9 việc. 1 việc chưa đóng:" kèm lý do từng việc.
- **Từ chối**: từng dòng, lý do bắt buộc, lưu ở `return_reason` và thành nhật ký trên phiếu. Tích xong lại thì xoá lý do.
- Việc mang sang tuần sau: khi dòng ở tuần sau **đã duyệt** thì chỉ thao tác ở đó, tuần cũ hiện "Chuyển sang tuần …". Chưa duyệt thì vẫn làm ở tuần cũ.

Tình trạng hiện trên bảng:

| Dòng, trạng thái phiếu | Chữ |
|---|---|
| nháp / nháp thiếu thiết bị / đã gửi | Nháp / Chưa chọn thiết bị / Chờ duyệt |
| 1, 12, 13 / 6 / 14 | Cần làm / Đang làm / Bị từ chối đóng |
| 9, 16 / 7 / 8 | Chờ đóng / Xong / Đã huỷ |
| 2, 3, 4, 10, 11, 15 | tên trạng thái của phiếu |

- **In**: PDF A4 ngang; tên xưởng, khoảng ngày, các cột STT, Thiết bị, Nội dung, Mảng, Ngày làm, Người giải quyết, Kết quả (ô trống để ghi tay), chỗ ký của người lập và người duyệt. Dài hơn một trang thì lặp tiêu đề bảng. Tuần còn dòng chưa duyệt thì ghi "Chưa duyệt" cạnh dòng đó. Gọi `log_export`.




<!-- AUTO-UI-SECTION-REQUIREMENTS-START -->
### UI Requirements Snapshot

- Selected concept: Bảng kế hoạch tuần
- Required surfaces: /weekly/ | /weekly/<xưởng>/<tuần>/ | /weekly/workshops/
- Critical flows: Nhập dòng → gửi → duyệt → tích xong → đóng | Trả lại, rút lại, từ chối đóng
- State model: empty | loading | error | success | disabled
- Trust signal: Queue state, selected record state, and audit state must stay in sync.
- Trust signal: Bulk and risky actions need clear confirmation and recovery.
- Trust signal: Degraded system state should use durable messaging, not transient toasts.
<!-- AUTO-UI-SECTION-REQUIREMENTS-END -->




## Architecture

```python
# apps/workorders/transitions.py
def apply(wo, key, *, by, notify: bool = True) -> WorkOrder

# apps/weekly/execution.py
def complete_item(item: WeekItem, day: date, result: str, *, by: User) -> WorkOrder
@dataclass(frozen=True)
class CloseReport: closed: list[str]; refused: list[tuple[str, str]]   # (mã phiếu, lý do)
def close_items(items: Sequence[WeekItem], *, by: User) -> CloseReport
def refuse_item(item: WeekItem, reason: str, *, by: User) -> WorkOrder
```

```
POST /weekly/items/<pk>/complete/   POST /weekly/items/<pk>/refuse/
POST /weekly/<ws>/<yyyy-mm-dd>/close/   item=<pk> lặp lại
GET  /weekly/<ws>/<yyyy-mm-dd>/print/
```

Ba hàm trên gọi `apply(..., notify=False)`. `complete_item` ghi ngày bằng `record_changes`, trong một transaction với hai lần chuyển.




<!-- AUTO-UI-SECTION-ARCHITECTURE-START -->
### UI Architecture Snapshot

- Block interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Modal behaviors: Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- Responsive strategy: Từ 768px là bảng; dưới 768px mỗi việc một khối
- Architecture guardrail: Keep filters, queue, detail, and audit layers connected.
- Architecture guardrail: Model saved views and queue transitions before visual polish.
<!-- AUTO-UI-SECTION-ARCHITECTURE-END -->




## Related Code Files

- Tạo: `apps/weekly/{execution,execution_views,print_view}.py`, `templates/weekly/{complete_form,refuse_form,close_report,week_sheet}.html`, `static/css/week-sheet.css`, `tests/weekly/{test_execution,test_print}.py`
- Sửa: `apps/workorders/transitions.py`, `apps/weekly/{board,urls}.py`, `static/js/week-board.js`, `apps/workorders/management/commands/seed_demo.py`, `docs/{user-guide,project-architecture,design-guidelines,project-spec}.md`, `tests/e2e/test_week_plan_flow.py`

<!-- AUTO-UI-PHASE-START -->
## UI Implementation Contract

- Phase focus: `implementation`
- Source artifact: `plans\261228-1454-weekly-plan-board-and-legacy-backlog\design\design-system\261228-1454-weekly-plan-board-and-legacy-backlog\PLAN-READY-UI.md`
- Structured source: `plans\261228-1454-weekly-plan-board-and-legacy-backlog\design\design-system\261228-1454-weekly-plan-board-and-legacy-backlog\design-system.json`
- Domain Pack: operations
- Selected Concept: Bảng kế hoạch tuần
- Recommended Direction: Bảng kế hoạch tuần
- Concept Rationale: Người dùng chốt 2026-12-28.
- Required Surfaces: /weekly/ | /weekly/<xưởng>/<tuần>/ | /weekly/workshops/
- Critical Flows: Nhập dòng → gửi → duyệt → tích xong → đóng | Trả lại, rút lại, từ chối đóng
- Block Interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Button Behaviors: Primary buttons advance the main task and stay closest to the active object. | Queue and approval actions should keep the selected record visible after success. | Secondary buttons preserve context and avoid competing with the main action. | Destructive buttons require high-contrast labeling and consequence text.
- Modal Behaviors: Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- Notification Behaviors: Inline validation appears before toasts for form or input problems. | Success toasts confirm completion and never carry the only next step. | Persistent banners are reserved for degraded system state, compliance, or queue-wide risk.
- Responsive Strategy: Từ 768px là bảng; dưới 768px mỗi việc một khối
- Motion Guidelines: Use low motion and reserve transitions for table state, drawers, and confirmations.
- Trust Signals: Queue state, selected record state, and audit state must stay in sync. | Bulk and risky actions need clear confirmation and recovery. | Degraded system state should use durable messaging, not transient toasts.
- Implementation Hints: Update queue and summary state immediately after record actions. | Preserve rollback or escalation paths after risky changes.
- Concept Drift To Avoid: Chỉ thao tác hàng loạt | Chỉ đổi giao diện
- Domain Success Checks: Users can triage without losing context. | Audit state survives queue transitions. | Risky actions remain recoverable after confirmation.
<!-- AUTO-UI-PHASE-END -->




## Implementation Steps

1. `test_execution.py`: từ 1 tới 9 có hai dòng nhật ký trạng thái; ngày tương lai bị từ chối; từ 14 tích lại được; thiếu một trong hai quyền thì 403 và phiếu không đổi; việc mang sang mà tuần sau còn nháp vẫn tích được ở tuần cũ; đóng 3 việc mà 1 việc vừa bị người khác huỷ thì 2 việc đóng, 1 việc có lý do; id của tuần hoặc Site khác nhận 404; bật email trong cấu hình thì vẫn không gửi thư nào.
2. `test_weekly_orders_in_reports`: phiếu tuần chưa xong có trong M3, đã đóng có trong M5.
3. Thêm `notify`; mặc định `True` nên nơi gọi khác không đổi.
4. View, form tại chỗ, ô chọn. JS chỉ thêm: đếm số đã chọn trên nút, chọn tất cả.
5. In: `render_pdf` với CSS riêng. `test_print.py`: tuần 10 việc ra đúng 1 trang, 40 việc ra nhiều trang có tiêu đề lặp; người Site khác nhận 404.
6. e2e `test_approve_and_close_click_counts`: đếm lần bấm thật khi duyệt và đóng 10 việc. e2e 375px: tích xong một việc.
7. `seed_demo`: 1 xưởng mẫu, 2 tuần, đủ các tình trạng ở bảng trên.
8. Hướng dẫn sử dụng: mục "Kế hoạch tuần" theo ba vai (lập, duyệt, thực hiện). Đặc tả: thêm FR-WK, FR-OLD. Kiến trúc: thêm `apps/weekly/` và thứ tự khoá mới.
9. `bash scripts/check.sh`, toàn bộ e2e, rồi `/code-review`.




<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-START -->
### UI Execution Checklist

- [ ] Implement required surfaces: /weekly/ | /weekly/<xưởng>/<tuần>/ | /weekly/workshops/
- [ ] Wire critical flows: Nhập dòng → gửi → duyệt → tích xong → đóng | Trả lại, rút lại, từ chối đóng
- [ ] Apply block interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- [ ] Implement responsive strategy: Từ 768px là bảng; dưới 768px mỗi việc một khối
- [ ] Cover accessibility constraints: Dùng hết bằng bàn phím | axe không có serious/critical | Vùng bấm 44px trên điện thoại
- [ ] Implement domain behavior: Update queue and summary state immediately after record actions.
- [ ] Implement domain behavior: Preserve rollback or escalation paths after risky changes.
- [ ] Avoid concept drift toward: Chỉ thao tác hàng loạt | Chỉ đổi giao diện
<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-END -->




## Todo List

- [ ] Tích xong, từ chối
- [ ] Đóng loạt, báo từng dòng
- [ ] Bản in
- [ ] Báo cáo, số lần bấm, điện thoại
- [ ] Dữ liệu mẫu, tài liệu

## Success Criteria

Năm tiêu chí ở đầu file. Sau khi bạn cho triển khai: chạy thử 1 xưởng 2 tuần, đo SC-WK-1 và SC-USE-1. Dưới 80% thì dừng, hỏi lý do, không mở rộng.




<!-- AUTO-UI-SECTION-SUCCESS-CRITERIA-START -->
### UI Success Checks

- Accessibility constraints: Dùng hết bằng bàn phím | axe không có serious/critical | Vùng bấm 44px trên điện thoại
- State matrix: empty | loading | error | success | disabled
- Plan acceptance gates: Confirm the primary user and the riskiest task path. | Confirm navigation depth before detailing visuals. | Choose one concept direction to carry into final UI spec: Command Center, Calm Analyst, Decision Desk. | Lock button, modal, and notification behavior before visual polish. | SC-OLD-1 | SC-WK-1 | SC-WK-2 | SC-WK-3 | SC-WK-4 | SC-USE-1
- Domain success check: Users can triage without losing context.
- Domain success check: Audit state survives queue transitions.
- Domain success check: Risky actions remain recoverable after confirmation.
<!-- AUTO-UI-SECTION-SUCCESS-CRITERIA-END -->




## Risk Assessment

| Rủi ro | Cách giảm |
|---|---|
| Giờ công thực tế của việc tuần là 0 | Chấp nhận: dữ liệu cũ cũng không có giờ; ai cần thì sửa trên phiếu trước khi đóng |
| Đóng loạt chậm khi nhiều dòng | Tối đa 100 dòng một lần, không gửi thư |
| Vẫn không ai dùng | SC-USE-1 là điểm dừng |

## Security Considerations

Mỗi phiếu kiểm quyền và Site riêng trong transaction của nó. Bản in chỉ đọc file trong `static/` (`StaticOnlyFetcher`) và đi qua `visible_to`.

## Next Steps

Ngoài phạm vi: FR-EZ-2, 3, 4.
