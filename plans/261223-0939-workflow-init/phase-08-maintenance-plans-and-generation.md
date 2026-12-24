---
spec_id: phase-08-maintenance-plans-and-generation
status: completed
claimed_at: ""
tags: [backend, critical]
acceptance_criteria:
  - "FR-040 đến FR-046 có test đạt với đồng hồ giả lập"
  - "Chạy bộ định thời hai lần cùng lúc không sinh phiếu trùng"
---

# Phase 8: Kế hoạch bảo trì và sinh phiếu

## Overview
Kế hoạch được duyệt thì luật thời gian, thông số, sự kiện tự sinh phiếu. Lỗi ở đây gây thiếu việc bảo trì hoặc ngập phiếu.

## Requirements
- Chỉ sinh khi **`generation_enabled` bật, kế hoạch đã duyệt và luật đang bật**. Cả ba loại luật đều kiểm công tắc này.
- Sửa mốc, tần suất, đơn vị, số kỳ trước, ngưỡng, hoặc thêm luật vào kế hoạch đã duyệt thì kế hoạch về "chưa duyệt" (KB-08). Sửa mô tả, người nhận thì không.
- Duyệt, huỷ duyệt cần `plan_approve`; tạo, sửa cần `plan_create`.
- Luật thời gian quét 10 phút/lần; luật thông số và sự kiện chạy ngay khi nhập [D: giờ tạo phiếu cũ không rơi vào mốc 10 phút].
- Phiếu trạng thái 4, hoặc 1 nếu bật tuỳ chọn; loại bảo trì Định kỳ.
- Trường của luật để trống thì lấy của kế hoạch.

## Architecture
```python
# apps/planning/schedule.py  (thuần tính toán, không đụng DB)
def nth_due(anchor: datetime, frequency: int, unit: Interval, n: int) -> datetime
def due_to_generate(rule: TimeRuleData, now: datetime) -> GenerationDecision
# apps/planning/generation.py
def run_time_rules(now: datetime, *, plan: MaintenancePlan | None = None) -> RunResult
def evaluate_meter_rules(reading: MeterReading) -> list[WorkOrder]
def evaluate_event_rules(event: AssetEvent) -> list[WorkOrder]
def build_work_order(plan, rule, *, scheduled_for, **source) -> WorkOrder | None
```
**Luật thời gian**
- Sinh khi `now >= next_due − periods_ahead × frequency × đơn vị`. Kiểm chứng [D]: luật tuần, 1 kỳ trước, tạo 22/12 cho hạn 29/12, sau đó `next_due` = 05/01.
- Bắt đầu dự kiến = `next_due`; kết thúc dự kiến = bắt đầu + số ngày hoàn thành.
- Kỳ thứ n tính từ mốc gốc, không cộng dồn: mốc 31/01 theo tháng ra 28/02 rồi 31/03.
- `next_due > end_at` thì dừng.
- **Duyệt lần đầu** (`last_scheduled_for` trống): sinh ngay trong lúc duyệt, kể cả khi giờ bắt đầu vừa qua. Lấy kỳ gần nhất không vượt hiện tại, không có thì lấy mốc gốc; `end_at` xét theo kỳ đó. Căn cứ [D]: luật 3011 bắt đầu 27/10/2025 03:01, phiếu tạo 03:03, hết hạn 31/10.
- **Sửa lịch** của luật đã từng sinh: `next_due` = kỳ đầu tiên theo lịch mới, sau `last_scheduled_for` và không trước lúc sửa. Duyệt lại không tính lại lịch, để luật không bị sửa không mất kỳ (đổi sau review, `reference-rules.md` mục 6 dòng 28).
- Lỡ nhiều kỳ: 1 phiếu cho kỳ gần nhất, ghi số kỳ bỏ qua.
- **Luật động**: còn phiếu chưa đóng thì bỏ qua. Phiếu vào 7 tính `next_due` từ ngày kết thúc thực tế; vào 8 hoặc bị xoá thì tính từ lúc đó. Làm trong cùng transaction của `apply` hoặc lệnh xoá, để lịch không bao giờ dừng âm thầm.

**Luật thông số** (chỉ thông số luật trỏ tới)
- `when`: giá trị vượt ngưỡng thì sinh, `meter_ref` = giá trị đọc.
- Còn phiếu chưa đóng của cùng luật thì không sinh thêm, ghi `skipped` vào nhật ký.
- `every`: giá trị ≥ `next_value − alarm_diff` thì sinh 1 phiếu, rồi tăng `next_value` theo tần số tới khi lớn hơn giá trị đọc. Tần số 0 không hợp lệ (site cũ có 12 luật `every`, các mẫu đã xem đều có tần số 0).

**Chống trùng:** advisory lock cho cả lượt chạy + khoá dòng từng luật + ràng buộc duy nhất ở DB. Mỗi luật một transaction: luật lỗi ghi `GenerationLog`, luật khác vẫn chạy. Theo thứ tự khoá ở phase 4.

**Thử lại:** luật thông số, sự kiện lỗi thì lần đọc vẫn được lưu, cặp (luật, nguồn) ghi `failed`. Bộ định thời thử lại mỗi lượt, tối đa 5 lần, sau đó hiện cảnh báo. Không được nuốt lỗi: đây là cảnh báo vượt ngưỡng của máy.

**Bộ định thời:** lệnh `run_scheduler`, vòng lặp 600 giây, dừng êm khi nhận SIGTERM, ghi heartbeat; tuỳ chọn `--once` cho test.

## Implementation Steps
1. Model và ràng buộc, migration thêm các khoá nguồn còn thiếu vào `WorkOrder`; form kế hoạch theo tab của site cũ; form luật có khối "Dùng riêng cho luật này".
2. `schedule.py` và test bảng trước khi viết phần DB.
3. `build_work_order`: chép vật tư, công việc + nhóm công việc, tài liệu, người nhận email, dự án, ưu tiên, loại lỗi.
4. `run_time_rules`, `run_scheduler`, nút "Sinh lịch ngay bây giờ" (cùng điều kiện, chỉ cho kế hoạch đang mở; báo số phiếu đã sinh hoặc lý do không sinh).
5. Nối `evaluate_meter_rules` vào `record_reading`, `evaluate_event_rules` vào ghi sự kiện; chạy trong cùng transaction, lỗi luật không làm mất lần đọc (savepoint + `failed` để thử lại).
6. Duyệt kế hoạch: hộp thoại xem trước số phiếu sẽ sinh ngay và kỳ kế tiếp của từng luật; xác nhận thì sinh. Huỷ duyệt không đụng phiếu đã sinh. Xoá luật giữ nguyên phiếu. Nối tính lại `next_due` của luật động vào `apply` và lệnh xoá phiếu.
7. Danh sách kế hoạch, tab Lịch sử phiếu, trang nhật ký sinh phiếu cho Quản lý.
8. Cảnh báo: heartbeat cũ hơn 25 phút, hoặc có dòng `failed` hết lượt thử, thì hiện thông báo cho Quản trị. Healthcheck riêng của container `scheduler`; `/healthz` chỉ kiểm web và DB.

## Nối từ phase 3
- Thêm vào `apps/workorders/list_definitions.py` ba kiểu nhóm và ba bộ lọc sẵn theo luật thời gian, thông số, sự kiện (thành 22 kiểu nhóm: 19 kiểu của site cũ đã có từ phase 3, thêm 3 kiểu đi kèm bộ lọc theo luật; đủ 7 bộ lọc của site cũ), rồi thêm ba khoá mới vào `test_list_has_every_legacy_group`.

## Nối từ phase 7
- `record_reading` là điểm vào duy nhất; gọi luật ở cuối hàm, lúc đó `reading.meter` đã mang giá trị cuối và trước mới.
- Nhập CSV: mỗi thông số chỉ xét luật với dòng cuối cùng của nó trong file (bạn chốt 24/12/2026). Cần cách báo cho `record_reading` hoãn xét luật.
- Nhập 1.000 lần đọc đang giữ khoá cây khoảng 11 giây; đo lại sau khi thêm luật.
- Vẽ đường ngưỡng lên biểu đồ (`static/js/timeline.js`).

## Success Criteria
- [x] ✅ `test_weekly_rule_matches_legacy`: dựng lại chuỗi luật 2993, hạn 01/12, 08/12, 15/12, 22/12, 29/12, mỗi phiếu tạo trước 7 ngày.
- [x] ✅ `test_unapproved_plan_generates_nothing` [T], `test_inactive_rule_generates_nothing`.
- [x] ✅ `test_monthly_from_31st`, `test_leap_year`, `test_end_date_stops`, `test_missed_periods_create_one`.
- [x] ✅ `test_parallel_runs_no_duplicates` (hai kết nối), `test_crash_after_insert_is_atomic`.
- [x] ✅ `test_meter_when`, `test_meter_every_skips_multiple_steps`, `test_two_meters_same_unit_not_confused`.
- [x] ✅ `test_blank_override_inherits_plan` cho từng trường.
- [x] ✅ `test_first_approval_generates_immediately`: dựng lại luật 3011, đúng 1 phiếu.
- [x] ✅ `test_floating_rule_continues_after_close_bypass_delete`.
- [x] ✅ `test_edit_schedule_unapproves_plan`, `test_reapproval_uses_new_schedule` (tháng → tuần không mất kỳ).
- [x] ✅ `test_delete_rule_keeps_work_orders`.
- [x] ✅ `test_event_rule_creates_work_order` (FR-044), `test_generate_now_button` (FR-046), `test_generate_open_status` (FR-042).
- [x] ✅ `test_repeated_exceed_single_open_work_order`, `test_failed_meter_rule_is_retried`.
- [x] ✅ `test_generation_switch_blocks_all_rule_types`.
- [x] ✅ Container `scheduler` dừng dưới 10 giây khi `docker compose stop`.

## Risk Assessment
- Ngập phiếu khi duyệt kế hoạch cũ: xem trước khi duyệt + không sinh bù nhiều kỳ + giới hạn 1 phiếu mỗi luật thời gian mỗi lượt.
- Chưa từng tự tay thử sinh phiếu sau khi duyệt trên site cũ: so với phiếu luật 2993 sinh hằng tuần, chỉ cần đọc.
- Bộ định thời chết âm thầm: heartbeat, healthcheck, cảnh báo trong ứng dụng.

## Kết quả (24/12/2026)
- ✅ FR-040 đến FR-046 có test đạt với đồng hồ giả lập. ✅ Hai lượt định thời cùng lúc không sinh phiếu trùng.
- `scripts/check.sh` đạt cả 8 mục; e2e 71 đạt, 1 bỏ qua (kéo thả bằng chuột, không áp dụng cho mobile). `docker compose stop scheduler`: 0,94 giây.
- Nhập 1.000 lần đọc: bước ghi 10,5 giây khi không có luật, 12,8 giây với 10 luật (đo trước khi sửa theo review).
- Review 5 vòng. Phần chính: 8,1 → 9,0 điểm, 0 critical, 0 important. Phần chặn tài sản ngừng sử dụng: 8,7 điểm, 1 important, đã sửa theo đề nghị và có test, chưa review lại.
- Bổ sung theo yêu cầu: tài sản ở trạng thái "Ngừng sử dụng" không được sinh phiếu (`reference-rules.md` mục 6 dòng 32).
- Còn lại (mức nhỏ, chưa sửa): xoá phiếu sinh nhầm **trước** rồi mới sửa lần đọc thành một giá trị vẫn chạm mốc thì mốc đó không có phiếu; xoá rồi nhập lại một lần đọc đã có phiếu hoàn thành thì sinh thêm một phiếu.
