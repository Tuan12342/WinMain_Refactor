---
spec_id: phase-03-work-order-detail
status: completed
claimed_at: ""
docs_impact: minor
docs_synced_at: "2026-12-28T07:50:00Z"
acceptance_criteria:
  - "✅ Đủ 15 trạng thái rơi vào đúng một bước, riêng 8 không có thanh"
  - "✅ Mọi ô nhập đang có vẫn còn, lưu và báo lỗi như cũ"
  - "✅ Badge nhãn gốc luôn hiện cạnh tên phiếu"
---

# Phase 3: Chi tiết phiếu

## Overview

FR-UI-6. Đầu trang có tên, badge, nút; thanh tiến trình; form bên trái; Tóm tắt và Trao đổi bên phải.

## Key Insights

- Các ô Tên, Tài sản, Tài sản liên quan, Tiến độ, Hình ảnh đang nằm ngoài tab. Chuyển vào tab Tổng quát thì phải thêm vào `TABS["general"]`, nếu không ô sai nằm trong tab ẩn mà trang không tự mở tab đó.
- `#order-costs` được HTMX thay ngoài luồng khi sửa vật tư, chi phí (`lines.html`). Chuyển sang Tóm tắt phải giữ nguyên id.
- Các ô nhập nằm ngoài thẻ `<form>` và gắn bằng thuộc tính `form`, nên đổi vị trí không làm mất dữ liệu gửi.
- `action_bar.html` và `chatter/panel.html` dùng chung với yêu cầu, kế hoạch, tài sản, thông số.

## Requirements

Thanh tiến trình:

| Bước | Mã trạng thái |
|---|---|
| Kiểm tra | 2, 4 |
| Duyệt mở | 15 |
| Thực hiện | 1, 12, 13, 6, 3, 10, 11, 14 |
| Duyệt đóng | 16, 9 |
| Hoàn thành | 7 |

- Bước trước là "xong", bước hiện tại có `aria-current="step"`, bước sau là "chưa tới"; phân biệt bằng hình chứ không chỉ màu, có chữ ẩn cho trình đọc màn hình. Trạng thái 7: cả năm bước là "xong", bước cuối là hiện tại.
- Dưới 768px chỉ hiện chữ của bước hiện tại; các bước khác giữ chữ ẩn.
- Thanh chỉ để xem, không bấm được.
- Tóm tắt, theo thứ tự: Hạn (kèm `due_note`), Tiến độ, Mức quan trọng, Mã tài sản, Mã vị trí, Bộ phận quản lý/sử dụng, Tham chiếu yêu cầu, Kế hoạch, Người tạo, Chi phí dự kiến, Chi phí thực tế.
- Dưới 992px: form, rồi Tóm tắt, rồi Trao đổi. Thanh nút dính đáy dưới 768px giữ nguyên.
- "Gửi bình luận" thành nút thường, vì mỗi màn hình một nút chính.
- Yêu cầu, kế hoạch, tài sản, thông số giữ bố cục cũ.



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

`apps/workorders/progress.py` (mới):

```python
@dataclass(frozen=True)
class Step:
    label: str
    state: Literal["done", "current", "todo"]

STEPS: tuple[tuple[str, frozenset[Status]], ...]

def steps_of(code: int) -> list[Step]   # [] với CANCELLED
```

Với trạng thái 7, bước cuối là `current`; template vẽ dấu "xong" cho nó vì đó là bước cuối.

`detail_context` thêm `"steps"` và `"due_note"`.

`workorders/detail.html`: ghi đè `crumb` (Bảo trì › Phiếu công việc › mã) và `page_head` (form `.order-head` có `h1` là tên phiếu, badge, thanh nút). Bỏ liên kết "Về danh sách" vì đường dẫn đã thay.



<!-- AUTO-UI-SECTION-ARCHITECTURE-START -->
### UI Architecture Snapshot

- Block interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Modal behaviors: Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- Responsive strategy: Từ 992px menu cố định và hai cột; dưới 992px một cột; dưới 768px danh sách thành khối
- Architecture guardrail: Keep filters, queue, detail, and audit layers connected.
- Architecture guardrail: Model saved views and queue transitions before visual polish.
<!-- AUTO-UI-SECTION-ARCHITECTURE-END -->



## Related Code Files

- Tạo: `apps/workorders/progress.py`, `templates/workorders/progress.html`, `templates/workorders/summary.html`, `static/css/order-layout.css`, `tests/workorders/test_progress.py`
- Sửa: `apps/workorders/detail_context.py`, `templates/workorders/{detail,tab_general,costs}.html`, `templates/core/chatter/panel.html`, `static/css/{app,order-form,records}.css`
- Sửa test: `tests/workorders/test_order_form.py`, `tests/e2e/test_work_order_form_flow.py`, `tests/e2e/test_work_order_list_flow.py::test_detail_and_chatter`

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

1. Viết `test_progress.py`:
   - `test_every_status_has_one_step`: duyệt mọi `Status`; mỗi mã thuộc đúng một bước, trừ `CANCELLED`; đúng một `current`.
   - `test_steps_around_current`: 9 → ba bước đầu `done`, "Duyệt đóng" `current`, "Hoàn thành" `todo`.
   - `test_cancelled_has_no_bar`: trang phiếu đã huỷ không có thanh nhưng vẫn có badge đúng nhãn.
   - `test_all_fields_are_still_on_the_page`: phiếu nháp, tập ô trong `shown` đều có trong HTML đúng một lần.
   - `test_error_in_moved_field_opens_general_tab`: gửi `tab=parts` với tên trống → `active_tab == "general"`.
2. Làm `progress.py`, `detail_context.py`, thêm `name, asset, related_assets, progress, image, clear_image` vào `TABS["general"]` và sửa ghi chú phía trên bảng đó.
3. `tab_general.html`: thêm phần "Thông tin chung" ở đầu, gồm các ô vừa chuyển. Tên để trọn hàng.
4. `detail.html`: lưới `minmax(0, 1.7fr) minmax(18rem, 1fr)` từ 992px. Khối lỗi nằm ngay dưới đầu trang, trên thanh tiến trình. Nút "Xoá phiếu…" ở cuối cột trái.
5. CSS vào `order-layout.css`; `order-form.css` đang 286 dòng nên chuyển phần kanban sang `static/css/kanban.css` để về dưới 200.
6. Giữ class `.order-title`, `.order-actions`, `#order-form`, `#order-costs`, `#chatter` vì JS, HTMX và test bám vào.
7. Kiểm bằng tay ở 1366 và 375: thêm vật tư thì chi phí ở Tóm tắt đổi ngay; lỗi ở tab ẩn thì bấm tên ô nhảy đúng chỗ.
8. Chạy `check.sh` và e2e.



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

- [x] `test_progress.py` và toàn bộ test phiếu đạt.
- [x] Ở 1366×768, phiếu đang thực hiện: tên, nút, thanh tiến trình và hàng tab thấy được mà không cuộn.
- [x] axe không có serious/critical ở `order-draft`, `order-refused`, `order-closed`, `order-lines`.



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
| Bảng vật tư, công việc chật trong cột trái | Bảng cuộn trong khung; xem ảnh `order-lines`. Vẫn khó dùng thì tab đó xếp dòng như ở 768px |
| Thanh tiến trình nói quá lời (14 là bị từ chối đóng nhưng nằm ở "Thực hiện") | Badge nhãn gốc luôn cạnh tên |
| Trao đổi hẹp làm tên file dài tràn | `overflow-wrap: anywhere` đã có; axe và kiểm cuộn ngang |

## Security Considerations

Tóm tắt chỉ dùng `source_request`, `source_plan` đã lọc theo phạm vi trong `detail_context`, không đọc thẳng từ phiếu.
