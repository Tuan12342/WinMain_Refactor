---
spec_id: phase-03-shared-list-framework-and-chatter
status: completed
claimed_at: ""
tags: [frontend, backend]
acceptance_criteria:
  - "✅ FR-070: tìm, lọc, nhóm nhiều cấp, lưu bộ lọc, khoảng ngày, xuất Excel, nhập CSV chạy trên danh sách phiếu"
  - "✅ FR-071: trao đổi, người theo dõi, nhật ký thay đổi gắn được vào mọi đối tượng"
  - "✅ Danh sách 5.000 phiếu mẫu: p95 dưới 2 giây"
  - "✅ Có biên bản chốt phần danh sách của ADR-001, do người dùng xác nhận"
---

# Phase 3: Khung danh sách và trao đổi

## Overview
Phần khó nhất của hướng tự viết. Dựng khung trên bảng phiếu công việc để lộ sớm giới hạn của HTMX.

## Requirements
- Danh sách phiếu: đủ 25 trường tìm, 7 bộ lọc sẵn, 19 kiểu nhóm của site cũ (`screen-catalog.md`, mục 383; đặc tả ghi 20, đếm lại được 19).
- Bốn cách xem phiếu: danh sách, kanban theo trạng thái, lịch, biểu đồ (FR-039); màu dòng theo `reference-rules.md` mục 4.
- Mọi trạng thái lọc nằm trong URL, gửi link cho người khác xem được (theo phạm vi của họ).



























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
```python
# apps/core/lists/definition.py
@dataclass(frozen=True)
class Column:  key: str; label: str; sort: str | None; render: str = "text"
@dataclass(frozen=True)
class GroupBy: key: str; label: str; field: str; kind: Literal["value", "month", "week", "year"]
class ListDefinition:
    key: str; model: type[Model]; columns: list[Column]; filterset: type[FilterSet]
    group_bys: list[GroupBy]; presets: dict[str, Preset]; date_fields: list[str]
    def queryset(self, user: User) -> QuerySet   # bắt buộc đi qua visible_to
```
- Nhóm: `?group=status,assignee,start_month`. Mỗi cấp một truy vấn đếm + tổng chi phí; bấm mở thì HTMX nạp cấp dưới; cấp lá phân trang 50 dòng. Nhóm trống hiện "(Chưa có)". Tháng, tuần tính theo giờ Việt Nam, tuần theo ISO.
- Tên cột, bộ lọc, nhóm chỉ nhận từ danh sách khai báo; tham số lạ bị bỏ qua.
- Xuất Excel dùng đúng queryset đang xem, `write_only`, mọi ô chữ ghi kiểu chuỗi để chặn công thức.
- Tham số bộ lọc đã lưu hoặc được chia sẻ luôn chạy với phạm vi của người đang xem.
- Nhập CSV: tải lên → xem trước, báo lỗi từng dòng → xác nhận → ghi trong một transaction. Mỗi danh sách tự khai cột được nhập; danh mục, tài sản, vật tư, nhân viên, thông số bật; phiếu chỉ nhận trường của bản nháp.
- Trao đổi: `{% chatter object %}` gồm bình luận, theo dõi, nhật ký. `ChangeLog` ghi ở tầng dịch vụ qua `record_changes(obj, before, after, by)`, không dùng signal.



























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
1. App `workorders`: model theo `data-model.md`, **trừ** khoá ngoại tới bảng của phase 6–8 (form để phase 4), factory, `seed_demo` thêm 5.000 phiếu (site cũ có 2.999).
2. `ListDefinition` + view chung + template; bộ lọc bằng django-filter; tìm không dấu bằng `unaccent`.
3. Nhóm nhiều cấp, sắp xếp, phân trang, khoảng ngày, bộ lọc sẵn.
4. `SavedFilter`: lưu, đặt mặc định, xoá; tham số được kiểm lại mỗi lần mở.
5. Xuất Excel, nhập CSV.
6. Kanban (SortableJS; thả thẻ gọi đúng dịch vụ chuyển trạng thái, phase 4 mới bật), lịch (đọc theo khoảng đang xem), biểu đồ cột theo tháng.
7. Ô chọn không đồng bộ: endpoint `/lookup/<key>/?q=` lọc theo quyền và Site, trả tối đa 30 dòng.
8. Trao đổi, theo dõi, đính kèm. File: tối đa 20 MB, danh sách loại cho phép, kiểm nội dung thật, tải về qua view kiểm quyền theo đối tượng gắn kèm.
9. Menu Bảo trì: Tất cả, Của tôi, Chưa hoàn thành, Đã hoàn thành, Quá hạn, Theo ngày. Tất cả là một `ListDefinition` với bộ lọc sẵn khác nhau.
10. **Điểm dừng ADR-001, phần danh sách**: đối chiếu từng bộ lọc, kiểu nhóm, cách xem, xuất Excel với đặc tả; ghi `reports/adr-001-checkpoint.md`; trình người dùng trước khi sang phase 4.



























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



























## Nối từ phase 2
- Tìm trong danh sách sinh `UPPER(UNACCENT(cột))`, còn chỉ mục trigram của tài sản là `UPPER(cột)` nên không được dùng. Đo trên 3.600 tài sản rồi chọn: bọc `unaccent` thành hàm immutable để lập chỉ mục, hoặc bỏ chỉ mục.
- Ô chọn tài sản gốc ở form Site đang liệt kê mọi tài sản; thay bằng ô tìm khi có.
- Bảng Comment, Attachment nối gián tiếp tới tài sản: khai trong `tests/scoping.py`.

## Success Criteria
- [x] `test_each_group_by` chạy đủ 19 kiểu nhóm, tổng số dòng các nhóm bằng tổng danh sách.
- [x] `test_three_level_grouping_with_nulls`, `test_unknown_filter_ignored`.
- [x] `test_export_matches_screen`: mở lại file, số dòng và nội dung khớp; ô `=1+1` là chuỗi.
- [x] `test_kanban_calendar_chart_same_rows` (FR-039): ba cách xem cùng bộ lọc cho cùng số phiếu.
- [x] `test_comment_follow_changelog` (FR-071), chạy trên hai model khác nhau.
- [x] `test_lookup_and_export_respect_site`, `test_attachment_denied_other_site`.
- [x] `test_preset_definitions`: Chưa hoàn thành, Đã hoàn thành, Quá hạn, Của tôi đúng định nghĩa; phiếu huỷ tiến độ 0 không nằm trong Quá hạn (KB-07).
- [x] Đo p95 với 5.000 phiếu: danh sách, nhóm 3 cấp, xuất Excel; ghi số vào báo cáo phase.

Số đo và đối chiếu: `reports/adr-001-checkpoint.md`. Còn chờ: người dùng xác nhận biên bản.



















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
- Nhóm + phân trang lồng nhau dễ phức tạp: giới hạn 3 cấp; cấp lá mới có phân trang.
- Khung ôm quá nhiều tính năng: chỉ thêm tuỳ chọn khi có danh sách thật cần.
- p95 không đạt: thêm chỉ mục theo truy vấn thật; vẫn không đạt thì đúng điều kiện 3 của ADR-001.
