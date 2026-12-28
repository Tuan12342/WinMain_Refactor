---
spec_id: phase-02-week-data-and-workshops
status: pending
acceptance_criteria:
  - "Quản trị khai được xưởng, đặt người giải quyết, người nghiệm thu, dự án mặc định"
  - "Người của Site khác không thấy xưởng, tuần, dòng việc (404)"
  - "Mỗi xưởng một tuần tối đa một bản ghi, kể cả khi hai người cùng thêm việc đầu tiên"
---

# Phase 2: Dữ liệu tuần và khai báo xưởng

## Overview

App mới `apps/weekly/`: bảng, phạm vi, hàm ngày, màn hình khai xưởng. Chưa có bảng tuần cho người dùng.

## Key Insights

- `CatalogDefinition` từ chối bảng có `visible_to`, nên khai xưởng phải có view riêng, theo mẫu màn hình Site.
- Mặc định của tuần cần chỗ lưu. Đặt ở xưởng thì khỏi thêm cột vào `Asset` và khỏi nhập lại mỗi tuần.
- Xem trang không được tạo bản ghi tuần; chỉ việc đầu tiên mới tạo.

## Requirements

- Xưởng: tài sản gốc (duy nhất), người giải quyết, người nghiệm thu, ưu tiên, dự án (đều không bắt buộc), đang dùng. Hai xưởng không được lồng nhau trên cây.
- Người nghiệm thu phải thấy tài sản của xưởng; dự án phải qua `check_project`.
- Không xoá xưởng, chỉ tắt. Xưởng tắt vẫn xem được tuần cũ, không thêm được việc.
- Tuần bắt đầu thứ Hai, theo giờ Asia/Ho_Chi_Minh.

## Architecture

```python
class Workshop(AuditedModel):            # asset_path = "asset"
    asset: OneToOne(Asset, PROTECT)
    assignee: FK(Employee, null); approver: FK(User, null)
    priority: FK(Priority, null); project: FK(Project, null)
    active: bool = True

class WeekPlan(AuditedModel):            # asset_path = "workshop__asset"
    workshop: FK(Workshop, PROTECT); starts_on: date
    assignee, approver, priority: FK null   # chép từ xưởng lúc tạo, sửa được cho tuần
    first_approved_at: datetime null
    submission: PositiveInteger = 0         # tăng khi gửi, rút, trả, duyệt
    # unique(workshop, starts_on); check: starts_on__iso_week_day = 1

class WeekItem(AuditedModel):            # asset_path = "week__workshop__asset"
    week: FK(WeekPlan, CASCADE, related_name="items")
    asset: FK(Asset, PROTECT, null)         # trống khi vừa dán, chưa chọn
    content: Char(255)                      # thành tên phiếu
    error_type: FK(ErrorType, null)         # nhãn "Mảng"
    work_date: date null
    state: draft | submitted | approved
    is_extra: bool = False                  # nhãn "Phát sinh"
    return_reason: Text blank
    client_key: UUID unique                 # gửi lại sau khi mất mạng không tạo dòng thứ hai
    work_order: FK(WorkOrder, SET_NULL, null, related_name="week_items")
    copied_from: FK(WeekItem, SET_NULL, null)   # chép lần hai không tạo trùng
    # unique(week, work_order); unique(week, copied_from); thứ tự hiện: pk

# apps/weekly/weeks.py
def week_start(day: date) -> date
def week_end_moment(start: date) -> datetime     # Chủ nhật 23:59
def parse_week(text: str) -> date | None         # chỉ nhận ISO, năm 2020..2200

# apps/weekly/services.py
def lock_week(workshop_pk: int, start: date, *, by: User) -> WeekPlan
    # lock_asset_tree → get_or_create → select_for_update; ném Http404 khi ngoài phạm vi
def assets_of(workshop: Workshop, user: User) -> QuerySet[Asset]
    # visible_assets(user) có path bắt đầu bằng path của xưởng
```

`roles.ACCESS`: `weekly.workshop` xem MAINTENANCE, thêm và sửa ADMIN; `weekly.weekplan`, `weekly.weekitem` xem MAINTENANCE (cho Trao đổi). Quyền thao tác vẫn theo Global Constraints. Đăng ký `register_chatter(WeekPlan)`.

## Related Code Files

- Tạo: `apps/weekly/{__init__,apps,models,weeks,services,workshop_forms,workshop_views,list_definitions,urls}.py`, `apps/weekly/migrations/0001_initial.py`, `templates/weekly/{workshop_list,workshop_form}.html`, `tests/weekly/{__init__,conftest,test_weeks,test_workshops,test_week_models}.py`
- Sửa: `config/settings/base.py`, `config/urls.py` (`weekly/`), `apps/accounts/roles.py`, `apps/core/navigation.py`, `tests/scoping.py`, `docs/project-architecture.md`

## Implementation Steps

1. `test_weeks.py`: thứ Hai trả chính nó; Chủ nhật trả thứ Hai trước đó; tuần vắt qua năm (2027-01-01 → 2026-12-28); chuỗi sai trả None.
2. Viết bảng, migration; thêm ba bảng vào `ISOLATED_MODELS` với hàm tạo theo Site.
3. `test_week_models.py`: chặn tuần không phải thứ Hai; hai luồng cùng `lock_week` chỉ ra một dòng (mẫu hai luồng ở `tests/planning/test_failures_and_races.py`).
4. Form và view xưởng: `/weekly/workshops/`, `/new/`, `/<pk>/`; quyền `weekly.add_workshop`, `weekly.change_workshop`; `Scope.SITE`.
5. `test_workshops.py`: lồng nhau bị từ chối cả hai chiều; người nghiệm thu ngoài Site bị từ chối; dự án Site khác bị từ chối; id của Site khác bị từ chối qua `assert_form_rejects_foreign_ids`; người không phải quản trị nhận 403.
6. Menu Cấu hình: "Xưởng lập kế hoạch tuần" với quyền `weekly.change_workshop`.
7. Kiểm: xoá tài sản đang là xưởng hoặc nằm trong dòng việc phải ra câu báo tiếng Việt, không phải lỗi 500.
8. `bash scripts/check.sh`. Mong đợi: mọi mục ĐẠT.

## Todo List

- [ ] Hàm ngày và test
- [ ] Ba bảng, migration, phạm vi, vai trò
- [ ] Màn hình khai xưởng
- [ ] Test đua, cách ly, xoá tài sản

## Success Criteria

Ba tiêu chí ở đầu file; `tests/assets/test_url_scope.py` và `tests/accounts/test_roles.py` xanh.

## Risk Assessment

| Rủi ro | Cách giảm |
|---|---|
| Xưởng thật không ứng với một nút trên cây | Hỏi ở điểm dừng trước khi viết bảng |
| Tài sản xưởng bị chuyển vào trong xưởng khác | Bảng tuần vẫn chạy theo đường dẫn hiện tại; form xưởng báo lồng nhau ở lần lưu sau |

## Security Considerations

Ô chọn dùng `ScopedModelChoiceField`; mọi view khai `scope`.

## Next Steps

Phase 3 dùng `lock_week`, `assets_of`, `WeekItem`.
