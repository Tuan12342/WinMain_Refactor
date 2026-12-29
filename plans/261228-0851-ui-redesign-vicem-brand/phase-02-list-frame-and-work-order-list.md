---
spec_id: phase-02-list-frame-and-work-order-list
status: completed
claimed_at: ""
docs_impact: minor
docs_synced_at: "2026-12-28T07:50:00Z"
acceptance_criteria:
  - "✅ SC-UI-1, SC-UI-3 (danh sách phiếu), SC-UI-6 đạt"
  - "✅ File Excel của phiếu vẫn đủ 15 cột như trước"
  - "✅ Bộ lọc đã lưu có nhiều preset vẫn cho đúng kết quả và hiện chip"
  - "✅ Các danh sách khác không mất chức năng nào"
---

# Phase 2: Khung danh sách và danh sách phiếu

## Overview

FR-UI-3, 4, 5. Khung mới dùng cho mọi danh sách; tab, bảng hai dòng và ô lọc hiện sẵn khai theo từng danh sách, hiện chỉ phiếu dùng.

## Key Insights

- `ListDefinition.columns` đang nuôi cả bảng, Excel, sắp xếp và ô ở trang chủ. Vì vậy thêm khai báo riêng cho bảng, không bớt `columns`.
- `ListState.chips()` còn dùng để ghi điều kiện vào nhật ký xuất file (`data_views.py:80`). Ẩn chip của tab phải làm ở trang danh sách, không sửa `chips()`, nếu không nhật ký sẽ thiếu điều kiện.
- Ô mặc định "Việc của tôi" lưu `preset=mine&preset=unfinished`: hai preset đều là tab.
- Menu "Bộ lọc đã lưu" chứa form POST nên không được đặt trong form tìm (form lồng form là HTML sai).

## Requirements

**Tab**
- Bấm tab: bỏ mọi preset thuộc nhóm tab, thêm preset của tab đó; giữ từ khoá, bộ lọc, nhóm, sắp xếp, cách xem và preset khác (ví dụ "Công việc trong tuần"); về trang 1.
- Tab đang chọn: URL có đúng một preset thuộc nhóm tab. Không có preset nào thì là "Tất cả". Có từ hai trở lên thì không tab nào sáng và tất cả hiện thành chip.
- Preset của tab đang chọn không hiện thành chip. "Xoá bộ lọc" giữ lại tab và cách xem.
- Preset đã là tab thì không lặp lại trong "Bộ lọc sẵn".
- Danh sách trống khi chỉ có tab: "Không có phiếu nào trong “Quá hạn”."

**Bảng phiếu**

| Cột | Dòng 1 | Dòng 2 | Sắp theo |
|---|---|---|---|
| Mã | mã, là liên kết | | `code` |
| Tên phiếu, tài sản | tên | đường dẫn đầy đủ của tài sản | `name` |
| Trạng thái | badge nhãn gốc; thêm badge "Tự sinh" nếu có | | `status__code` |
| Người giải quyết | tên, hoặc "Chưa giao" | | `assignee__name` |
| Hạn | `dd-mm-yyyy`, hoặc "–" | "Quá hạn N ngày", thêm ", tự sinh" nếu phiếu tự mở | `planned_end` |
| Ưu tiên | tên | | `priority__value` |

- N = số ngày lịch từ hạn tới hôm nay, ít nhất là 1 (hạn đúng 00:00 hôm nay đã tính là quá hạn). Hiện với mọi phiếu thoả `overdue()`, gồm cả trạng thái 2, để khớp tab Quá hạn; màu dòng vẫn theo quy tắc cũ.
- Dưới 768px vẫn dùng `workorders/row.html` như hiện nay.

**Khung**
- Đầu trang: `h1`, cách xem, nút "Thêm …" (nút chính duy nhất), menu "Xuất, nhập". Không có quyền nhập thì chỉ là nút "Xuất Excel".
- Khung gồm: tab (nếu có), hàng tìm và lọc, chip, nội dung, phân trang.
- "Tìm", "Áp dụng", "Lưu bộ lọc" thành nút thường.
- Dưới 768px: ô lọc hiện sẵn và khoảng ngày chỉ hiện khi mở "Bộ lọc và nhóm"; tab cuộn ngang trong khung của nó.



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

`apps/core/lists/definition.py` (187 dòng: đưa phần mới vào `apps/core/lists/table.py` để không quá 200):

```python
# table.py
@dataclass(frozen=True)
class CellNote:
    text: str
    is_late: bool = False

@dataclass(frozen=True)
class QuickTab:
    label: str
    offered: Callable[[Any], bool] = lambda user: True
    is_alert: bool = False   # số tô đỏ khi > 0

# Column thêm:       second: Callable[[Any], CellNote | None] | None = None;  empty: str = "–"
# ListDefinition thêm: table_columns: tuple[Column, ...] = ()   # trống thì dùng columns
#                      quick_tabs: Mapping[str, QuickTab] = {}   # khoá là khoá của preset
#                      inline_filters: tuple[str, ...] = ()      # có thì khoảng ngày vào khối gập
#                      def table_columns_for(self, user) -> tuple[Column, ...]
```

`register_list` báo `ValueError` khi: cột của `table_columns` có `path` không nằm trong `columns` (sắp xếp sẽ hỏng), `quick_tabs` có khoá không phải preset, `inline_filters` có tên không thuộc filterset.

`apps/core/lists/tabs.py` (mới):

```python
@dataclass(frozen=True)
class TabLink: label: str; url: str; count: int; is_current: bool; is_alert: bool

def offered_tabs(state) -> dict[str, QuickTab]
def current_tab(state) -> str | None          # "" là Tất cả, None là không tab nào
def tabs_of(state) -> list[TabLink]           # [] khi danh sách không khai tab
```

- `ListState.queryset(presets: list[str] | None = None)`: `None` thì dùng `self.presets`.
- Đếm bằng một câu: `state.queryset(presets=<preset không phải tab>).aggregate(all=Count("pk"), mine=Count("pk", filter=...), ...)`. Điểm bắt đầu vẫn là `definition.queryset(user)`, nên đi qua đúng bộ lọc Site.
- `chips_of(state, without_preset="")`; `ListState.chips()` gọi không tham số như cũ.

`apps/workorders/tones.py` (mới): chuyển `tone` từ `list_definitions.py` (227 dòng) sang, thêm `due_note(order) -> CellNote | None`. Phase 3 dùng lại.



<!-- AUTO-UI-SECTION-ARCHITECTURE-START -->
### UI Architecture Snapshot

- Block interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Modal behaviors: Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- Responsive strategy: Từ 992px menu cố định và hai cột; dưới 992px một cột; dưới 768px danh sách thành khối
- Architecture guardrail: Keep filters, queue, detail, and audit layers connected.
- Architecture guardrail: Model saved views and queue transitions before visual polish.
<!-- AUTO-UI-SECTION-ARCHITECTURE-END -->



## Related Code Files

- Tạo: `apps/core/lists/table.py`, `apps/core/lists/tabs.py`, `apps/workorders/tones.py`, `templates/core/lists/tabs.html`, `templates/core/lists/head.html`, `static/css/list-frame.css`, `tests/workorders/test_quick_tabs.py`, `tests/workorders/test_order_table.py`
- Sửa: `apps/core/lists/{definition,state,chips,views,group_views}.py`, `apps/core/templatetags/lists.py`, `apps/workorders/list_definitions.py`, `apps/core/navigation.py`, `templates/core/lists/{page,toolbar,table,row,groups,kanban,calendar,chart,timeline}.html`, `templates/assets/tree.html` (dùng chung `list-head`, `view-tabs`), `static/js/selects.js` (chữ gợi ý của ô lọc hiện sẵn), `static/css/{list-toolbar,data-lists}.css`
- Sửa test: `tests/workorders/test_views.py::test_menu_marks_current_preset`, `tests/e2e/test_work_order_list_flow.py`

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

1. Viết `test_quick_tabs.py` trước (dùng fixture `plant`: Site A, Site B):
   - `test_tab_counts_match_rows`: với mỗi tab, có và không kèm `q=`, `status=`: `count` bằng `context["total"]` khi mở `url` của tab; phiếu của Site B không được tính.
   - `test_tab_replaces_tab_but_keeps_other_filters`: từ `preset=mine&preset=week&q=lò&group=status` bấm Quá hạn → presets là `week, overdue`, `q` và `group` còn nguyên.
   - `test_two_tab_presets_light_no_tab`: `preset=mine&preset=unfinished` → không tab nào `is_current`, có 2 chip.
   - `test_awaiting_tab_needs_approval_right`: người không có quyền duyệt không thấy tab; URL `preset=awaiting_me` vẫn chạy và hiện chip.
   - `test_counts_use_one_query`: số truy vấn của `tabs_of` là 1.
   - `test_export_log_keeps_tab_condition`: xuất với `preset=overdue` thì nhật ký vẫn ghi "Quá hạn".
2. Viết `test_order_table.py`:
   - `test_excel_keeps_every_column`: 15 tiêu đề, đúng thứ tự như trước.
   - `test_due_note` (tham số hoá): hạn hôm qua → "Quá hạn 1 ngày"; 00:00 hôm nay → "Quá hạn 1 ngày"; hai ngày trước → "Quá hạn 2 ngày"; `generated_open` → thêm ", tự sinh"; hạn mai, trạng thái 7, 8, hoặc không có hạn → không có.
   - `test_old_sort_link_still_works`: `sort=asset_name` (cột không còn trên bảng) vẫn sắp xếp đúng.
   - `test_table_column_must_exist_in_columns`: khai sai thì `register_list` báo `ValueError`.
3. Làm `table.py`, `tabs.py`, các sửa trong khung; `views.py`, `group_views.py`, `list_row` chuyển sang `table_columns_for`. Excel và `dashboard.py` giữ `columns_for`.
4. Khai cho phiếu: `table_columns`, `quick_tabs` (nhãn `today` là "Theo ngày"; `overdue` có `is_alert`; `awaiting_me` có `offered=lambda user: bool(approves(user))`), `inline_filters=("status", "assignee")`.
5. Menu: bỏ `mine`, `unfinished`, `finished`, `overdue`, `today`; "Tất cả phiếu" đổi thành "Phiếu công việc".
6. Template: `head.html` vào `{% block page_actions %}`; `page.html` bọc trong `<section class="list-frame">`. Trong `.list-bar`, form tìm và menu "Bộ lọc đã lưu" là hai phần tử cạnh nhau. Khối gập giữ chữ "Bộ lọc và nhóm"; khi mở thì chiếm trọn hàng dưới (`flex-basis: 100%`).
7. CSS: bỏ viền của `.table-scroll.is-main` khi ở trong khung; tính lại `max-height` để phân trang nằm trong màn hình 768px; ô lọc hiện sẵn rộng 11–14rem, chọn nhiều giá trị thì xuống dòng, không đẩy nút ra ngoài.
8. Sửa test cũ: menu sáng "Phiếu công việc" với cả `view=list` và `preset=overdue`. Thêm e2e `test_work_order_table_fits_the_screen`, `test_first_order_is_visible_on_phone`, và bấm qua từng tab.
9. Đo trên `seed_demo` (5.000 phiếu): thời gian trả trang danh sách trước và sau, 10 lần lấy trung vị. Tăng quá 50 ms thì chỉ đếm Của tôi và Quá hạn. Ghi số đo vào `reports/`.
10. Chụp mọi danh sách đã đăng ký ở hai bề ngang, mỗi danh sách các cách xem nó có; chạy `check.sh` và e2e.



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

- [x] SC-UI-1, SC-UI-6 đạt; phiếu đầu tiên thấy trọn trong màn hình 375×812.
- [x] Excel không đổi; bộ lọc đã lưu và link cũ vẫn chạy.
- [x] Số đo ở bước 9 có trong báo cáo.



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
| Sửa khung chung làm lệch danh sách khác | Khai báo mới đều có mặc định như cũ; bước 10 chụp hết |
| Nhãn trạng thái dài ("Yêu cầu định kỳ,chờ kiểm tra") làm bảng tràn | Badge được xuống dòng; SC-UI-1 đo với nhãn dài nhất |
| Bảng trong nhóm hẹp hơn khung | Vẫn cuộn ngang trong nhóm; tiêu chí chỉ áp cho bảng chính |

## Security Considerations

Số đếm lộ dữ liệu nếu bỏ qua phạm vi Site: chỉ được tính từ `ListState.queryset`, có test SC-UI-6.
