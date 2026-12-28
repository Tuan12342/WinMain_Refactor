---
spec_id: phase-03-week-drafting-board
status: pending
tags: [ui, frontend]
acceptance_criteria:
  - "Mở Kế hoạch tuần là thấy tuần này của xưởng mình; chuyển tuần trước, tuần sau được"
  - "Nhập Thiết bị, Nội dung, bấm Enter là có dòng mới, không tải lại trang"
  - "Dán 10 dòng chữ thành 10 việc; việc chưa chọn thiết bị hiện rõ"
  - "Mất mạng khi thêm dòng: chữ còn nguyên, gửi lại không ra hai dòng"
  - "375px: không cuộn ngang, thêm được một việc (SC-WK-4)"
---

# Phase 3: Màn hình lập tuần

## Overview

FR-WK-1..5. Người lập nhập, sửa, xoá, dán, chép việc ở trạng thái nháp.

## Key Insights

- `LineSection` thay nguyên bảng sau mỗi lần lưu và mở form theo từng dòng; ở đây cần dòng nhập luôn mở và ô chọn giới hạn theo xưởng. Mượn cách làm (`data-focus`, `line-focus.js`, `line_version`), không dùng khung đó.
- `LookupView` không nhận xưởng. `selects.js` gọi `${data-lookup}?q=`, nên chỉ cần một URL riêng của xưởng trả cùng dạng JSON.
- Lỗi mạng đã có `showFailure` trong `app.js` giữ nguyên form; chỉ thiếu chống trùng, nên có `client_key`.

## Requirements

- `/weekly/` chuyển tới tuần này của xưởng xem gần nhất (session `weekly_workshop`), chưa có thì xưởng đầu tiên theo tên. Có từ hai xưởng thì hiện ô chọn xưởng.
- Chưa có xưởng nào: câu giải thích; quản trị có thêm nút "Thêm xưởng".
- Ngày trên URL không phải thứ Hai thì chuyển về thứ Hai của tuần đó; sai định dạng thì 404.
- Cột: STT, Thiết bị (tên, dòng hai là đường dẫn), Nội dung, Mảng, Ngày làm, Tình trạng, thao tác.
- Dòng nhập: Thiết bị và Nội dung bắt buộc; Mảng, Ngày làm không bắt buộc và giữ giá trị cho dòng kế. Ngày làm phải nằm trong tuần.
- Chỉ dòng `draft` sửa, xoá được. Người không có quyền thêm phiếu chỉ xem.
- "Mặc định của tuần" (người giải quyết, người nghiệm thu, ưu tiên) nằm trong khối gập, sửa được khi tuần chưa có dòng nào đã gửi hoặc đã duyệt.
- **Dán**: tối đa 100 dòng; bỏ dòng trống và đầu mục (`-`, `•`, `*`, `1.`, `1)`). Dòng dài quá 255 ký tự thì báo số thứ tự và chưa ghi gì. Mỗi dòng thành việc nháp chưa có thiết bị, không tự đoán.
- **Chép từ tuần trước** (tuần gần nhất trước đó có việc), hai lựa chọn: "Việc chưa xong" và "Cả danh sách".

| Việc ở tuần trước | "Việc chưa xong" | "Cả danh sách" |
|---|---|---|
| Nháp, chờ duyệt | chép thành việc mới | chép thành việc mới |
| Phiếu chưa đóng, không ở 9, 16 | mang theo phiếu cũ | mang theo phiếu cũ |
| Phiếu ở 9, 16 | bỏ qua | chép thành việc mới |
| Phiếu 7, 8 hoặc đã xoá | bỏ qua | chép thành việc mới |

- Việc mang theo phiếu cũ: `work_order` đặt sẵn, khoá Thiết bị và Nội dung, nhãn "Tiếp từ tuần trước". Mọi việc chép ghi `copied_from`, nên chép lần hai không tạo trùng. Ngày làm của mọi việc chép để trống.
- Tài sản đã sang nơi người xem không thấy: hiện "Thiết bị ngoài phạm vi của bạn", không lộ tên.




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

```
GET  /weekly/                              → chuyển hướng
GET  /weekly/<ws>/<yyyy-mm-dd>/            BoardView
POST /weekly/<ws>/<yyyy-mm-dd>/items/      thêm dòng          → #week-board
GET  /weekly/items/<pk>/?edit=1            mở form một dòng   → #week-board
POST /weekly/items/<pk>/                   lưu; action=delete → #week-board
POST /weekly/<ws>/<yyyy-mm-dd>/defaults/   mặc định của tuần
GET,POST /weekly/<ws>/<yyyy-mm-dd>/paste/  dán nhiều dòng
POST /weekly/<ws>/<yyyy-mm-dd>/copy/       scope=unfinished|all
GET  /weekly/workshops/<ws>/assets/?q=     JSON {"items":[{"value","text"}]}, tối đa 30
```

```python
# apps/weekly/board.py  (chỉ đọc)
@dataclass(frozen=True)
class BoardRow: item: WeekItem; label: str; css: str; can_edit: bool; asset_text: str; place: str
def build_board(workshop: Workshop, start: date, user: User, **options: Any) -> dict[str, Any]

# apps/weekly/drafting.py  (ghi)
def add_item(workshop, start, form, *, by) -> WeekItem      # client_key đã có thì trả dòng cũ
def split_lines(text: str) -> list[str]
def paste_items(workshop, start, lines: list[str], *, by) -> int
def copy_items(workshop, start, scope: Literal["unfinished", "all"], *, by) -> int
```

Trùng `client_key` chỉ trả dòng cũ khi cùng tuần; khác tuần thì báo lỗi.




<!-- AUTO-UI-SECTION-ARCHITECTURE-START -->
### UI Architecture Snapshot

- Block interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Modal behaviors: Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- Responsive strategy: Từ 768px là bảng; dưới 768px mỗi việc một khối
- Architecture guardrail: Keep filters, queue, detail, and audit layers connected.
- Architecture guardrail: Model saved views and queue transitions before visual polish.
<!-- AUTO-UI-SECTION-ARCHITECTURE-END -->




## Related Code Files

- Tạo: `apps/weekly/{board,drafting,forms,board_views,item_views,copy_views}.py`, `templates/weekly/{board,board_table,board_row,item_form,paste,no_workshop}.html`, `static/css/week-board.css`, `static/js/week-board.js`, `tests/weekly/{test_board,test_drafting,test_copy}.py`, `tests/e2e/test_week_plan_flow.py`
- Sửa: `apps/weekly/urls.py`, `apps/core/navigation.py` ("Kế hoạch tuần", đầu nhóm Bảo trì, quyền `workorders.view_workorder`), `apps/core/lists/lookups.py` (cho `LookupSelect` nhận URL có sẵn)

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

1. `test_drafting.py`: thêm dòng; thiếu thiết bị báo lỗi ở ô; thiết bị ngoài xưởng bị từ chối; ngày ngoài tuần bị từ chối; gửi hai lần cùng `client_key` ra một dòng; sửa dòng đã gửi bị từ chối; `line_version` cũ bị từ chối.
2. `split_lines`: thử với chữ có đầu mục, dòng trống, `\r\n`, và nội dung bắt đầu bằng số thật như "2 bơm nước kiểm tra phớt" (phải giữ nguyên số 2).
3. `test_copy.py`: mỗi ô của bảng chép một trường hợp; chép hai lần; không có tuần trước thì báo "Chưa có tuần nào trước đó".
4. View đọc, rồi view ghi. Mỗi lần ghi gọi `lock_week` và ghi một dòng `log_event` vào `WeekPlan`.
5. JS chỉ làm ba việc: sinh `client_key` mới sau khi thêm xong, giữ Mảng và Ngày làm cho dòng kế, hỏi lại khi rời trang mà ô Nội dung còn chữ. Không lưu gì ở trình duyệt.
6. Cách ly: `assert_url_isolated` cho mọi URL trên, kể cả JSON tìm thiết bị.
7. Số truy vấn của bảng 10 dòng và 30 dòng phải bằng nhau (`django_assert_num_queries`).
8. e2e hai bề ngang: thêm 2 việc bằng bàn phím; cắt mạng bằng `network_down` rồi gửi lại; dán 3 dòng; `assert_page_ok`.
9. `bash scripts/check.sh` và e2e. Mong đợi: ĐẠT, axe không có lỗi serious/critical.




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

- [ ] Dịch vụ nháp và test
- [ ] Bảng tuần, điều hướng, ô tìm thiết bị
- [ ] Thêm, sửa, xoá tại chỗ
- [ ] Dán, chép
- [ ] Màn hình hẹp, e2e

## Success Criteria

Năm tiêu chí ở đầu file.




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
| Enter trong ô Thiết bị gửi form thay vì chọn mục | e2e bắt trường hợp này |
| Con trỏ mất sau khi HTMX thay bảng | Dùng `data-focus` như bảng dòng con |
| Màn hình quá dày trên điện thoại | Dưới 768px mỗi việc một khối; Mảng và Ngày làm xếp dưới |

## Security Considerations

Ô tìm thiết bị chỉ trả tài sản vừa thuộc xưởng vừa trong Site người hỏi. Nội dung dán được escape như mọi ô chữ; giới hạn 100 dòng.

## Next Steps

Phase 4 đổi `state` của các dòng này.
