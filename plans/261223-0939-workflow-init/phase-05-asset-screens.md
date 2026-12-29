---
spec_id: phase-05-asset-screens
status: completed
claimed_at: ""
tags: [frontend, backend]
acceptance_criteria:
  - "✅ FR-012 đến FR-016 có test đạt, trừ chi tiết hiệu chuẩn và bảo hành (P3)"
  - "✅ Đổi vị trí giữ nguyên lịch sử và cập nhật quyền xem theo Site mới"
---

# Phase 5: Màn hình tài sản

## Overview
Cây, danh sách và form tài sản, cùng thao tác Thay đổi vị trí có lưu vết.

## Requirements
- Menu: Tất cả, Cơ sở vật chất/Vị trí, Thiết bị, Công cụ dụng cụ (lọc theo `asset_class`), Phụ tùng trên thiết bị, Lịch sử thay đổi vị trí.
- FR-013: dạng `năm.tháng`, tháng 2 chữ số. 23/06/2021 tính tới 23/12/2026 → `5.06`. Ngày ở tương lai hoặc trống → để trống.
- FR-014: "Tài sản cha" chỉ nhập lúc tạo; sau đó chỉ đổi qua hộp thoại.



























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
# apps/assets/durations.py
def years_months(since: date | None, today: date) -> str | None
# apps/assets/relocation.py
def relocate(asset: Asset, *, target: Asset, location_code: LocationCode | None, moved_at: datetime,
             responsible: Employee | None, reason: str, by: User) -> LocationHistory
```
- `relocate` từ chối: đích là chính nó hoặc con cháu nó; đích ngoài phạm vi Site của người dùng. Khoá cây, **đọc lại `asset` và `target` từ DB**, kiểm phạm vi và con cháu, chuyển nhánh, dựng lại `full_name`, ghi lịch sử, tất cả trong một transaction.
- Chuyển sang Site khác thì phiếu, yêu cầu, kế hoạch của tài sản đi theo, vì Site tính từ cây. Hộp thoại phải báo điều này.
- Cây nạp từng cấp bằng HTMX; ô tìm trả danh sách phẳng kèm đường dẫn. Người dùng nhiều Site thấy mỗi gốc Site là một nút trên cùng.



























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
1. `ListDefinition` cho 4 danh sách tài sản, cột và bộ lọc theo `screen-catalog.md` mục 375–378.
2. Cây nạp dần, chuyển qua lại với dạng bảng.
3. Form theo tab: Tổng quát, Thông tin chung, Vật tư + BOM, Thông số/Sự kiện, Bảo hành (chỉ ngày), Nhà cung cấp – Đối tác, Nhân viên, Tài liệu, Lịch sử. Tab chỉ nạp khi mở.
4. 4 ảnh: giới hạn 5 MB, tự tạo bản thu nhỏ, xoá metadata ảnh.
5. "Cập nhật vật tư từ BOM": thêm dòng thiếu theo BOM đã chọn; dòng đã có giữ nguyên số lượng người dùng nhập.
6. Tab Thông số, tab Lịch sử phần yêu cầu và kế hoạch để chỗ trống; phase 6, 7, 8 tự nối phần của mình. Tab Lịch sử ở phase này: vật tư đã dùng (phiếu 7, 8) và dự kiến (phiếu khác), phiếu mở, phiếu đóng, tổng chi phí, đổi vị trí. Tất cả chỉ đọc.
7. Hộp thoại Thay đổi vị trí và `relocate`.
8. Tab sự kiện: ghi `AssetEvent`; phase 8 nối sinh phiếu.
9. Xoá tài sản: chặn khi còn tài sản con hoặc phiếu (phase 6–8 thêm yêu cầu, thông số, kế hoạch bằng khoá ngoại `PROTECT`); gợi ý chuyển "Ngừng sử dụng".



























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
- Không lưu tài sản bằng `AuditedModelForm.save()`: nó ghi mọi cột, đè `path`, `numchild`, `full_name` mà phiên khác vừa đổi. Viết `update_asset(asset, *, by, **fields)` trong `services.py`: khoá cây, đọc lại, đặt lại `asset_class` theo danh mục, lưu bằng `update_fields`.

## Nối từ phase 3
- `back_url` của nhập CSV tài sản đang trỏ về chính trang nhập; đổi sang danh sách tài sản.
- Tài sản đã đăng ký trao đổi, form tài sản chỉ cần `{% chatter object %}`. Hàm sửa, chuyển vị trí gọi `record_changes`.

## Success Criteria
- [x] `test_years_months`: 23/06/2021 → `5.06`; 22/06 và 24/06; năm nhuận; ngày tương lai.
- [x] `test_relocate_rejects_descendant_and_out_of_scope`, `test_relocate_moves_subtree_and_scope`, `test_parent_field_ignored_on_update`.
- [x] `test_bom_update_is_repeatable`: bấm hai lần không nhân đôi dòng.
- [x] `test_concurrent_nested_relocations`: hai kết nối chuyển hai nhánh lồng nhau, `Asset.find_problems()` rỗng.
- [x] Mở gốc cây với 3.600 tài sản dưới 1 giây; mở form dưới 1 giây.
- [x] Danh sách, cây, form, ảnh, tab lịch sử qua test cách ly Site.



























<!-- AUTO-UI-SECTION-SUCCESS-CRITERIA-START -->
### UI Success Checks

- Accessibility constraints: Tương phản chữ 4.5:1 | Dùng được bằng bàn phím, thấy rõ focus | Trạng thái luôn có chữ, không chỉ dựa vào màu | Vùng bấm tối thiểu 24px, 44px trên điện thoại
- State matrix: empty | loading | error | success | disabled
- Plan acceptance gates: Confirm the primary user and the riskiest task path. | Confirm navigation depth before detailing visuals. | Choose one concept direction to carry into final UI spec: Command Center, Calm Analyst, Decision Desk. | Lock button, modal, and notification behavior before visual polish. | SC-001 | SC-002 | SC-003 | SC-004
- Domain success check: Users can triage without losing context.
- Domain success check: Audit state survives queue transitions.
- Domain success check: Risky actions remain recoverable after confirmation.
<!-- AUTO-UI-SECTION-SUCCESS-CRITERIA-END -->



























## Giả định khi làm (chờ đối chiếu với site cũ)
- Đổi vị trí sang Site khác: phiếu bị gỡ dự án của Site cũ (dự án còn hợp lệ thì giữ), nhật ký phiếu ghi có gỡ nhưng không ghi tên. Không tự lấy lại được (người dùng chốt 2026-12-24).
- Cột "Tổng chi phí" chỉ hiện với người được xem phiếu; site cũ hiện cho mọi người (người dùng chốt 2026-12-24). Tổng này cộng chi phí thực tế của mọi phiếu gắn thẳng với tài sản, không tính tài sản con.
- "Vị trí chi tiết" sửa thẳng trên form thì vào nhật ký, không vào Lịch sử thay đổi vị trí.
- Một vật tư có trong hai BOM thì lấy dòng của BOM đứng trước. BOM đang gán cho tài sản thì không xoá được.
- Ảnh bị thu về cạnh dài 2.560 px; từ chối ảnh trên 25 triệu điểm ảnh.
- Tài sản chưa tới ngày bắt đầu bảo hành không tính là còn hay hết hạn; site cũ tính là hết hạn.

## Risk Assessment
- Chuyển nhầm nhánh lớn: hộp thoại nêu số tài sản bị chuyển; `LocationHistory` đủ thông tin để chuyển ngược.
- Site cũ báo "Parent ID Is not valid" khi thử, chưa rõ lý do: quy tắc phạm vi Site ở đây là suy đoán hợp lý, ghi trong bản chạy song song.
