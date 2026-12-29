---
spec_id: phase-01-tokens-shell-login
status: completed
claimed_at: ""
docs_impact: minor
docs_synced_at: "2026-12-28T07:50:00Z"
acceptance_criteria:
  - "✅ Màu và nút phẳng theo Global Constraints ở mọi trang"
  - "✅ Menu gập theo nhóm, tự mở nhóm của trang đang xem, kể cả trang chi tiết; mở được khi tắt JS"
  - "✅ SC-UI-2 đạt"
  - "✅ Trang đăng nhập có logo ViCem"
---

# Phase 1: Token, vỏ, menu, đăng nhập

## Overview

FR-UI-1, 2, 8. Đổi màu, nút, khung trang cho toàn app. Chưa đụng khung danh sách và menu phiếu.

## Key Insights

- Dải màu của nút nằm ở `background-image: var(--tblr-btn-gradient)`, bóng ở `--tblr-btn-box-shadow`, đặt trên `.btn-primary`, `.btn-danger`... Đặt ở `:root` không có tác dụng; phải ghi đè trên `.btn`, với độ ưu tiên cao hơn.
- Tabler tự tính màu hover từ `--tblr-primary-darken` và liên kết từ `--tblr-link-color`: đặt cả hai cho đúng màu đã chốt.
- Trang chi tiết có địa chỉ `/work-orders/12/`, còn mục menu là `/lists/work-orders/`. Hiện nay không mục nào sáng ở trang chi tiết, nên nhóm sẽ không tự mở nếu không khai thêm.
- Tabler đặt nền trong suốt bằng `!important` cho `.offcanvas-lg` ở ≥992px; `app.css` đang ghi đè cũng bằng `!important`, phải giữ cách đó với màu mới.

## Requirements

- Token mới trong `static/css/tokens.css`; `app.css` nạp file này đầu tiên.
- Menu: "Bảng làm việc" là liên kết; 7 nhóm còn lại là `<details>`, có icon. Chỉ nhóm của trang đang xem có `open`. Không nhớ nhóm người dùng tự mở.
- Từ 992px menu đứng yên khi cuộn trang và tự cuộn bên trong nếu dài. Dưới 992px vẫn là menu trượt.
- Thanh đầu hiện đường dẫn "Nhóm › Mục"; `h1` chuyển xuống đầu nội dung.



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

`apps/core/navigation.py`:

- `NavSection(label: str, items: tuple[NavItem, ...], icon: str = "")`. Icon: Yêu cầu sửa chữa `message`, Bảo trì `tool`, Tài sản `engine`, Quản lý sử dụng `gauge`, Kho `package`, Báo cáo `report`, Cấu hình `settings`.
- `NavItem.covers: tuple[str, ...] = ()`: đầu địa chỉ của các trang con ngoài danh sách.

| Mục | `covers` |
|---|---|
| Tất cả yêu cầu | `/repair-requests/`, `/import/repair-requests/` |
| Tất cả phiếu | `/work-orders/`, `/import/work-orders/` |
| Kế hoạch bảo trì | `/maintenance-plans/` |
| Nhật ký sinh phiếu | `/maintenance-plans/logs/` |
| Tất cả tài sản | `/assets/`, `/import/assets/` |
| Thông số | `/meters/`, `/import/meters/` |
| Lịch sử thông số | `/meters/readings/`, `/import/meter-readings/` |

- Chọn mục sáng: phần khớp dài nhất trong `url` và `covers` của mọi mục. `matched_length(request, item) -> int` thay cho `is_current`; điều kiện `preset` chỉ áp cho `url`.
- Context: `nav_sections` có thêm `icon`, `is_open`; thêm `nav_current: {"section", "label", "url"} | None`.

`templates/base.html`:

- `{% block crumb %}`: mặc định in nhóm và mục từ `nav_current`; ở đúng trang danh sách thì mục là chữ, ở trang con là liên kết.
- `{% block page_head %}` đầu `<main>`: `<div class="page-head"><h1>{% block heading %}{% endblock %}</h1>{% block page_actions %}{% endblock %}</div>`. Phase 2, 3 dùng các block này.



<!-- AUTO-UI-SECTION-ARCHITECTURE-START -->
### UI Architecture Snapshot

- Block interactions: Keep queue, record detail, and audit trail adjacent for fast triage. | Record actions should update queue and KPI state immediately. | Escalation and rollback paths must stay available after risky changes.
- Modal behaviors: Use modals for destructive confirmation, approval confirmation, or short exception workflows. | Use drawers or inspector panes for supplemental detail that should not wipe queue context.
- Responsive strategy: Từ 992px menu cố định và hai cột; dưới 992px một cột; dưới 768px danh sách thành khối
- Architecture guardrail: Keep filters, queue, detail, and audit layers connected.
- Architecture guardrail: Model saved views and queue transitions before visual polish.
<!-- AUTO-UI-SECTION-ARCHITECTURE-END -->



## Related Code Files

- Tạo: `static/css/tokens.css`, `static/css/sidebar.css` (chuyển các luật `.app-sidebar*`, `.app-nav*` sang), `tests/core/test_navigation.py`
- Sửa: `apps/core/navigation.py`, `templates/base.html`, `templates/centered.html`, `static/css/{app,components,calendar,dashboard,list-toolbar,lists,data-lists,meters,records,selects,assets,order-form,planning}.css`, `static/img/favicon.svg`
- Sửa test: `tests/core/test_pages.py`, `tests/e2e/test_admin_flow.py`, `tests/e2e/test_login_flow.py`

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

1. Chạy e2e trên mã hiện tại, chép `test-results/` sang `test-results-before/` (thêm vào `.gitignore`) để so ảnh ở phase 4.
2. `tokens.css`: chuyển khối `:root` từ `app.css`, đặt màu theo Global Constraints (kèm `--tblr-primary-rgb: 18, 96, 110`, `--tblr-primary-darken: #0c4a56`, `--tblr-link-color: #0a6b80`) và thêm: `--app-line: #dde3e4`, `--app-border: #8b939e` (viền ô nhập), `--app-hover: #f1f3f5`, `--app-tint: #e8f2f3`, `--app-chip: #e3e8e9`, `--app-side: #14262e`, `--app-side-text: #d3dde0`, `--app-side-hover: #1c333d`, `--app-side-on: #24414c`, `--app-side-accent: #f0d99a`.
3. Nút phẳng: `.app .btn, .centered .btn { background-image: none; box-shadow: none; }`; nút thường có viền `--app-border`.
4. Thay màu ghi cứng bằng token: `#8d8d8d` → `--app-border`; `#f0f0f0` → `--app-hover`; `#edf5ff`, `#d0e2ff` khi là nền lựa chọn → `--app-tint`; `#0043ce` khi là chữ liên kết → `--tblr-link-color`; `#0f62fe` → `--tblr-primary`; `#393939` khi là nút đang chọn → `--tblr-primary`; `#e0e0e0` của chip → `--app-chip`; `#f4f4f4` → `--tblr-body-bg`. **Không đổi**: `.status-*`, `.tone-*`, `.flag-*`, `.log-*`, màu cảnh báo, `maintenance-sheet.css`, `timeline.js`.
5. Viết `tests/core/test_navigation.py`:
   - `test_group_of_current_page_is_open`: với `/`, `/lists/work-orders/`, `/work-orders/<pk>/`, `/assets/<pk>/`, `/meters/<pk>/`: đúng nhóm có `is_open`, các nhóm khác không; ở `/` không nhóm nào mở.
   - `test_most_specific_item_wins`: `/assets/sites/` sáng "Site", `/maintenance-plans/logs/<pk>/` sáng "Nhật ký sinh phiếu", `/repair-requests/new/` sáng "Gửi yêu cầu", danh sách yêu cầu với `preset=waiting` sáng "Giải quyết yêu cầu".
   - `test_hidden_section_does_not_leak`: nhân viên tài sản không có quyền xem phiếu thì `nav_sections` không có nhóm Bảo trì.
6. Sửa `navigation.py` rồi `base.html`. Nhóm: `<details class="nav-group"{% if section.is_open %} open{% endif %}><summary>icon, tên, chevron</summary><ul>`. Bỏ `h2`, giữ `nav aria-label="Menu chính"`.
7. `sidebar.css`: `position: sticky; top: 0; align-self: flex-start; height: 100dvh; overflow-y: auto` từ 992px; hàng 36px, 44px trên màn hình cảm ứng; `:focus-visible` trong menu dùng `--app-side-accent`; mục đang chọn vừa đổi màu vừa đậm chữ.
8. Đầu menu: nền trắng, `report-logo.png` cao 36px, `alt="ViCem Bút Sơn"`, liên kết về trang chủ. `centered.html`: logo cao 48px và dòng "WinMain CMMS". Trang 500 không có context nên chỉ dùng `{% static %}`.
9. `favicon.svg`: nền đổi sang `#12606E`.
10. Sửa test: `test_every_icon_used_exists_in_sprite` gồm cả icon của nhóm; `open_menu_item` mở nhóm chứa mục nếu đang đóng; thêm e2e `test_closed_menu_fits_the_screen` và `test_menu_opens_without_javascript` (context `java_script_enabled=False`, bấm `summary` thấy mục).
11. Chạy `bash scripts/check.sh` và e2e; xem ảnh ở cả hai bề ngang.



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

- [x] SC-UI-2 đạt; menu dùng được bằng bàn phím và khi tắt JS.
- [x] `grep -nE '#(0f62fe|0043ce|8d8d8d|f0f0f0)' static/css/*.css` chỉ còn các dòng màu trạng thái trong `records.css`.
- [x] `scripts/check.sh` và e2e đạt.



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
| Nút trong suốt (`btn-ghost-*`) trên nền tối mất tương phản | Nút đóng menu nằm trên dải trắng của logo; axe quét ảnh `menu` ở 375px |
| `h1` xuống nội dung làm trang có `h1` và `h2.record-name` sát nhau | Chấp nhận ở các trang "chỉ nhận vỏ"; phase 3 gộp cho phiếu |
| `h1` chiếm chỗ ở 375px | Phase 2 đo bằng SC-UI-3 |

## Security Considerations

Ẩn mục menu chỉ để gọn; view vẫn tự kiểm quyền, không đổi.
