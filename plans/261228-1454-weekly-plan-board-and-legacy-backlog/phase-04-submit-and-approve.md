---
spec_id: phase-04-submit-and-approve
status: pending
acceptance_criteria:
  - "Duyệt cả tuần bằng một nút và một lần xác nhận; mọi việc chờ duyệt thành phiếu Mở, hoặc không việc nào"
  - "Phiếu có đủ thiết bị, người giải quyết, người nghiệm thu, dự án, hạn cuối tuần (SC-WK-3)"
  - "Trả lại kèm lý do; người lập thấy lý do và sửa được"
  - "Việc thêm sau khi duyệt có nhãn Phát sinh, chờ duyệt riêng"
  - "Người duyệt không bao giờ duyệt nội dung khác với nội dung đã xem"
---

# Phase 4: Gửi duyệt, duyệt, phát sinh

## Overview

FR-WK-6, FR-WK-7. Dòng đi `draft → submitted → approved`; duyệt thì sinh phiếu.

## Key Insights

- Phiếu tạo thẳng ở trạng thái Mở (1), bỏ bước 15. Đây là chỗ duy nhất bỏ bước, nên phải kiểm `wo_open` và ghi rõ ai duyệt.
- `create_work_order` ném `ValidationError`; một dòng lỗi thì cả lượt phải quay lại, và người duyệt phải biết dòng nào.
- Sinh phiếu không gửi email, giống phiếu do kế hoạch sinh.

## Requirements

- **Gửi**: mọi dòng `draft`. Chặn khi còn dòng chưa có thiết bị, hoặc tuần thiếu người giải quyết hay người nghiệm thu; nêu đúng dòng, ô cần sửa. Gửi xong dòng bị khoá.
- **Rút lại**: người có quyền lập đưa mọi dòng `submitted` về `draft`.
- **Duyệt**: tất cả dòng `submitted`, trong một transaction. Hộp hỏi lại: "Duyệt 10 việc của tuần 28-12 đến 03-01? Mỗi việc thành một phiếu ở trạng thái Mở."
- Duyệt xong: dòng thành `approved` và nối với phiếu, `submission` tăng 1, `first_approved_at` được ghi nếu còn trống.
- **Trả lại**: lý do bắt buộc, áp cho mọi dòng `submitted`, ghi vào `return_reason` và Trao đổi. Gửi lại thì xoá lý do.
- `submission` trên form khác giá trị đang lưu: từ chối với mã 409, hiện bảng mới, không làm gì.
- **Phát sinh**: dòng thêm khi `first_approved_at` đã có thì `is_extra = True`.
- Trang chủ: người có `wo_open` thấy "N kế hoạch tuần chờ bạn duyệt", kèm liên kết tới từng tuần; không có thì không hiện gì.

Giá trị của phiếu sinh ra:

| Trường | Lấy từ |
|---|---|
| Tên, tài sản, mảng | dòng việc |
| Người giải quyết, người nghiệm thu, ưu tiên | tuần |
| Dự án | xưởng; không còn hợp lệ với tài sản thì để trống và ghi nhật ký |
| Loại bảo trì | Định kỳ (`PERIODIC` ở `apps/planning/builder.py`) |
| Bắt đầu dự kiến | ngày làm 00:00; trống thì thứ Hai của tuần |
| Kết thúc dự kiến | Chủ nhật 23:59 |
| Người tạo | người duyệt |

- **Việc mang theo phiếu cũ**: không tạo phiếu; dời `planned_end` tới cuối tuần, đặt `is_backlog = False`, ghi nhật ký hạn cũ và mới. Phiếu đã ở 7, 8, 9 hoặc 16 thì lượt duyệt dừng và nêu dòng đó.

## Architecture

```python
# apps/weekly/approval.py
class RowProblems(ValidationError): rows: dict[int, str]   # pk dòng → lý do
def submit_week(week: WeekPlan, *, by: User) -> int
def withdraw_week(week: WeekPlan, *, by: User) -> int
def return_week(week: WeekPlan, reason: str, submission: int, *, by: User) -> int
def approve_week(week: WeekPlan, submission: int, *, by: User) -> list[WorkOrder]

# apps/weekly/order_builder.py
def order_of(item: WeekItem, week: WeekPlan, *, by: User) -> WorkOrder
def extend_order(item: WeekItem, week: WeekPlan, *, by: User) -> WorkOrder

# apps/weekly/templatetags/weekly.py
@register.inclusion_tag("weekly/alerts.html")
def weekly_alerts(user) -> dict[str, Any]
```

`POST /weekly/<ws>/<yyyy-mm-dd>/actions/` với `action=submit|withdraw|return|approve`, trả về `#week-board`. Trước khi tạo phiếu, `approve_week` kiểm lại tài sản còn dưới xưởng và người duyệt còn thấy nó.

Nhật ký: trên phiếu, "Trạng thái: (trống) → Mở, duyệt theo kế hoạch tuần 28-12-2026"; trên tuần, số việc và người làm.

## Related Code Files

- Tạo: `apps/weekly/{approval,order_builder,action_views}.py`, `apps/weekly/templatetags/{__init__,weekly}.py`, `templates/weekly/{actions,return_form,alerts}.html`, `tests/weekly/{test_approval,test_order_builder,test_extra_items}.py`
- Sửa: `apps/weekly/{board,drafting,urls}.py`, `templates/weekly/board_table.html`, `templates/core/home.html`, `templates/workorders/summary.html` (liên kết "Kế hoạch tuần"), `apps/workorders/detail_context.py`, `tests/e2e/test_week_plan_flow.py`

## Implementation Steps

1. `test_approval.py`: gửi thiếu thiết bị; thiếu quyền `wo_open` nhận 403 và không có phiếu; `submission` cũ nhận 409; dòng thứ ba lỗi thì không phiếu nào được tạo và bộ đếm không tăng; hai người duyệt cùng lúc chỉ ra một bộ phiếu; người duyệt của Site khác nhận 404.
2. `test_approved_orders_are_complete`: so từng ô với bảng ở trên; phiếu không có trong Quá hạn vào Chủ nhật, có vào thứ Hai kế tiếp.
3. `test_order_builder.py`: việc mang theo giữ nguyên số phiếu, hạn dời, có nhật ký; phiếu vừa đóng thì báo đúng dòng.
4. `test_extra_items.py`: duyệt, thêm 1 việc, gửi, duyệt; phiếu cũ không đổi; dòng mới có nhãn.
5. Viết dịch vụ, rồi view và nút theo quy tắc "một nút chính" của `plan.md`.
6. Cảnh báo trang chủ: một câu truy vấn, qua `visible_to`; người không có `wo_open` không tốn truy vấn nào.
7. Trang phiếu: liên kết về tuần gần nhất chứa phiếu, chỉ khi người xem thấy tuần đó. Phiếu bị xoá thì dòng việc hiện "Phiếu đã xoá".
8. e2e: lập 2 việc, gửi, đăng nhập người duyệt, trả lại, sửa, gửi, duyệt.
9. `bash scripts/check.sh` và e2e. Mong đợi: ĐẠT.

## Todo List

- [ ] Gửi, rút, trả lại
- [ ] Duyệt, sinh phiếu, mang phiếu cũ
- [ ] Phát sinh
- [ ] Cảnh báo trang chủ, liên kết hai chiều
- [ ] Test đua, e2e

## Success Criteria

Năm tiêu chí ở đầu file.

## Risk Assessment

| Rủi ro | Cách giảm |
|---|---|
| Bỏ bước kiểm tra trái quy định | Điều kiện ở điểm dừng; nhật ký ghi đủ người duyệt |
| Khoá chéo với bộ định thời | Cùng thứ tự: cây → tuần → phiếu → bộ đếm; test hai luồng |
| Dời hạn che việc làm chậm | Nhãn "Tiếp từ tuần trước" và nhật ký hạn cũ |

## Security Considerations

Quyền và Site kiểm lại trong transaction, không dựa vào nút đang hiện. Lý do trả lại là chữ thường, tối đa 1.000 ký tự.

## Next Steps

Phase 5 thao tác trên phiếu đã sinh.
