---
spec_id: phase-01-legacy-backlog-and-awaiting-me
status: completed
claimed_at: ""
docs_impact: minor
docs_synced_at: "2026-12-28T08:45:00Z"
acceptance_criteria:
  - "✅ SC-OLD-1: Quá hạn, Của tôi, Chưa hoàn thành, Chờ tôi duyệt không còn phiếu tồn; Tất cả phiếu và báo cáo không đổi số"
  - "✅ Chuyển trạng thái một phiếu tồn thì phiếu trở lại các danh sách thường"
  - "✅ Chờ tôi duyệt chỉ có phiếu ghi tên tôi hoặc chưa ghi ai; có lối xem tất cả"
  - "✅ Migration chạy xuôi và lùi được; bản mã liền trước vẫn thêm được phiếu"
---

# Phase 1: Tách phiếu tồn, sửa Chờ tôi duyệt

## Overview

FR-OLD-1, FR-OLD-2, FR-EZ-1. Nhỏ, dùng được ngay, không phụ thuộc bảng tuần.

## Key Insights

- `legacy_id` cho biết phiếu từ web cũ nhưng không cho biết đã có ai xử lý lại, nên cần một cột riêng.
- `overdue()` ở `statuses.py` chỉ được preset dùng, và `due_note` phải khớp với nó. `unfinished()` còn được sinh phiếu và báo cáo M2 dùng: không sửa.
- Ô trang chủ lưu khoá preset, nên sửa điều kiện preset là các ô đã ghim đổi theo.
- Lệnh nạp dữ liệu cũ chạy sau migration trên DB mới, nên nó phải tự đặt cột này.

## Requirements

- Phiếu tồn: có `legacy_id`, trạng thái không phải 7, 8, và chưa có ai đổi trạng thái trên web mới (không có `ChangeLog` field `status` với `legacy_id` trống).
- Rời: Của tôi, Chưa hoàn thành, Quá hạn, Chờ tôi duyệt, và ô trang chủ dùng các bộ lọc đó. Còn ở: Tất cả, tìm kiếm, bộ lọc theo ngày, theo luật, báo cáo, trang tài sản.
- Tab mới "Tồn từ web cũ", đứng cuối, không tô đỏ.
- Dòng phiếu tồn không tô màu quá hạn; dòng hai của cột Hạn ghi "Tồn từ web cũ". Trang phiếu có badge cùng chữ.
- "Chờ tôi duyệt": trạng thái tôi được duyệt, và người nghiệm thu là tôi hoặc trống. Trên tab đó có liên kết "Xem tất cả phiếu tôi được duyệt", mở bộ lọc sẵn `awaiting_all`.

## Architecture

```python
# apps/workorders/models.py
is_backlog = models.BooleanField(
    "tồn từ web cũ", default=False, db_default=False, editable=False)

# apps/workorders/statuses.py
def backlog() -> Q: ...   # Q(is_backlog=True) & unfinished()
def current() -> Q: ...   # Q(is_backlog=False)
def overdue() -> Q: ...   # unfinished() & current() & Q(planned_end__lte=start_of_today())

# apps/workorders/list_definitions.py, PRESETS
# mine, unfinished: thêm & current()
# awaiting_me: awaiting(user) & current() & (Q(approver=user.pk) | Q(approver__isnull=True))
# awaiting_all: awaiting(user) & current(), nhãn "Tất cả phiếu tôi được duyệt"
# backlog: nhãn "Tồn từ web cũ"

# apps/core/lists/table.py, QuickTab
wider: str = ""        # khoá preset rộng hơn
wider_label: str = ""  # chữ của liên kết
```

`transitions.apply` đặt `is_backlog = False` ở mọi lần chuyển và thêm tên cột vào `update_fields`.

## Related Code Files

- Sửa: `apps/workorders/{models,statuses,transitions,tones,list_definitions}.py`, `apps/core/lists/{table,tabs,views}.py`, `templates/core/lists/tabs.html`, `templates/workorders/summary.html`, `static/css/list-frame.css`, `apps/legacy/{tables_order,order_rules}.py`, `docs/{user-guide,design-guidelines,project-architecture}.md`
- Tạo: `apps/workorders/migrations/0007_workorder_is_backlog.py`, `0008_mark_legacy_backlog.py`, `tests/workorders/test_backlog.py`
- Sửa test: `tests/workorders/{test_quick_tabs,test_filters,test_order_table}.py`, `tests/core/test_dashboard.py`, test của `tests/legacy` nếu nó liệt kê cột

## Implementation Steps

1. Viết `test_backlog.py` trước:
   - `test_backlog_leaves_working_lists`: 2 phiếu quá hạn, 1 là tồn. Tab Quá hạn = 1, Tồn = 1, Tất cả = 2; M3 vẫn có cả hai.
   - `test_any_transition_returns_order`: chạy `start` trên phiếu tồn quá hạn, `is_backlog` thành False và phiếu có trong `overdue`.
   - `test_closed_backlog_is_not_listed`: huỷ phiếu tồn thì tab Tồn = 0.
   - `test_awaiting_me_is_personal`: phiếu của người khác không có; phiếu trống người nghiệm thu có; `awaiting_all` có đủ.
   - `test_mark_legacy_backlog`: gọi hàm của migration trên 4 phiếu (cũ mở, cũ đóng, cũ mở đã đổi trạng thái trên web mới, mới mở); chỉ phiếu đầu được đánh dấu.
2. Thêm cột và migration 0007. Migration 0008 dùng một câu `update`, hàm lùi là `noop`; không đổi `updated_at`.
3. Sửa `statuses`, `transitions`, `tones`, preset, tab.
4. Thêm `wider` vào `QuickTab`; `check_table` báo lỗi khi khoá không có trong `presets`. View truyền URL `state.url(preset=[wider])` khi tab đang chọn có `wider`.
5. Lệnh nạp: thêm `is_backlog` vào `derived`, `OrderRules` tính từ trạng thái cũ khác 7, 8.
6. Cập nhật test đếm tab từ 7 lên 8. Giữ `test_counts_use_one_query`: vẫn một câu truy vấn.
7. Sửa tài liệu; thêm KB-12 vào `plans/261223-0939-workflow-init/reference-rules.md` mục 5.
8. Chạy `bash scripts/check.sh`, rồi `docker compose --profile e2e run --rm e2e pytest -m e2e`. Mong đợi: mọi mục ĐẠT.

## Todo List

- [x] Test
- [x] Cột, hai migration
- [x] Preset, tab, màu, liên kết xem tất cả
- [x] Lệnh nạp dữ liệu cũ
- [x] Tài liệu, check.sh, e2e

## Success Criteria

- Bốn tiêu chí ở đầu file.
- Sau khi triển khai (bạn quyết lúc nào): số ở Quá hạn bằng số phiếu quá hạn không có `legacy_id`, và Tất cả phiếu bằng số trước khi cập nhật. Ghi lại hai số trước và sau.

## Risk Assessment

| Rủi ro | Cách giảm |
|---|---|
| Người dùng tưởng mất phiếu | Tab Tồn hiện ngay cạnh, kèm số; ghi trong hướng dẫn |
| Lùi bản mã sau migration | `db_default=False`: mã cũ thêm phiếu không cần biết cột |
| 403 phiếu chờ đóng rời ô của người duyệt | Đúng yêu cầu; vẫn đóng được từ tab Tồn |

## Security Considerations

Preset chỉ thu hẹp; phạm vi vẫn từ `visible_to`. `awaiting_all` không cho thêm quyền nào.

## Kết quả (2026-12-28)

- `check.sh`: các mục tĩnh đạt; pytest 1797 đạt, 1 hỏng (`test_m4_with_3000_orders_is_fast`, đo thời gian, do chạy cùng lúc với e2e). Chạy riêng: đạt, 4,8 giây.
- e2e: 93 đạt, 1 bỏ qua có sẵn (kéo thả bằng chuột).
- Migration: xuôi, lùi, xuôi trên DB phát triển (DB này không có phiếu cũ; việc đánh dấu kiểm bằng test).
- Review 9,1/10, đã sửa đủ năm góp ý. Bộ lọc sẵn chuyển sang `apps/workorders/presets.py` để file dưới 200 dòng.
- Còn lại khi triển khai: ghi số Quá hạn, Tất cả phiếu trước và sau.

## Next Steps

Điểm dừng trong `plan.md`.
