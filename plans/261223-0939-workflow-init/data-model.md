# Mô hình dữ liệu P1

Nguồn: `discovery/site/field-dictionary.csv`. Tên bảng, trường bằng tiếng Anh; nhãn hiển thị lấy nhãn tiếng Việt của site cũ.
Mọi bảng nghiệp vụ có `legacy_id` (số nguyên, duy nhất, cho phép trống) để chuyển dữ liệu chạy lại được, và `created_at/by`, `updated_at/by`.

## Ứng dụng và bảng

| App | Bảng | Trường chính (ngoài phần chung) |
|---|---|---|
| `core` | `SavedFilter` | user, list_key, name, params (JSON), is_default, is_pinned, pin_order, pin_display (ô trên Bảng làm việc). Ô mặc định đã thêm ghi ở `User.offered_tiles` |
| `core` | `ExportLog` | user, title, detail (điều kiện), row_count, exported_at |
| | `Comment`, `Follower`, `ChangeLog`, `Attachment` | gắn đối tượng bằng content type + object id (trường `target`); file đính kèm chưa có nút xoá; ChangeLog lưu trường, giá trị cũ, giá trị mới |
| | `DocumentCounter` | key (duy nhất), last_value |
| | `UsedImport` | id (mã lần xem trước CSV đã nhập), used_at; tự xoá sau 2 ngày |
| | `GeneralSetting` | đúng 1 dòng: unit_of_time (`hours`/`minutes`), send_mail (mặc định tắt), generation_enabled (công tắc chung của mọi luật sinh phiếu) |
| `accounts` | `User` | kế thừa AbstractUser + must_change_password |
| | `Employee` | code, name, user (1–1, trống được), department, job, manager, work_email, work_phone, mobile, active |
| | `Department` (parent, manager), `Job` | |
| `catalogs` | `WorkOrderStatus`, `MaintenanceType` | code (duy nhất, không sửa, **bằng `id` của site cũ**, không phải `system_code` cũ), name |
| | `Priority`, `ErrorType`, `ErrorLevel`, `DowntimeType`, `WorkOrderType`, `MiscCostType`, `EventType`, `PhaseArising` | code/value, name, description, active |
| | `Uom`, `Partner`, `Part` | Part: code, name, uom, price. Bảng tối thiểu, P2 mở rộng |
| | `Task` (method, expected_results, estimate_hours), `TaskGroup` (M2M Task) | |
| `assets` | `Asset` (cây) | xem dưới |
| | `AssetCategory` (cây, sys_code 1/2/3), `AssetStatus` (`blocks_generation`: chặn tự sinh phiếu), `ImportanceLevel`, `LocationCode` | |
| | `Site` | name, root (Asset, trống được), users, is_system |
| | `Project` | name, site, description, start/end |
| | `AssetPart`, `Bom`, `BomLine`, `AssetPartner`, `AssetEvent`, `LocationHistory` | |
| `workorders` | `WorkOrder`, `WorkOrderTask`, `WorkOrderPart`, `WorkOrderCost`, `DowntimeHistory` | xem dưới |
| `requests` | `RepairRequest`, `RepairRequestPart` | liên kết 1–1 chỉ lưu ở `WorkOrder.repair_request` |
| `meters` | `Meter`, `MeterReading` | xem dưới |
| `planning` | `MaintenancePlan`, `TimeRule`, `MeterRule`, `EventRule`, `PlanPart`, `RulePart`, `GenerationLog`, `SchedulerHeartbeat` (1 dòng, lượt chạy gần nhất) | xem dưới |

Tên gói `requests` trùng thư viện Python phổ biến, nên app đặt là `apps.repair_requests`.

## Điểm phải đúng

**Asset** – `treebeard MP_Node`.
- `full_name` lưu sẵn dạng `Cha / Con`; đổi tên hoặc chuyển vị trí thì cập nhật cả nhánh trong cùng transaction.
- `asset_class` (1 vị trí, 2 thiết bị, 3 dụng cụ) chép từ gốc của `AssetCategory`.
- `code` **không** duy nhất: dữ liệu cũ có 16 tài sản không mã và 11 mã trùng. Form chỉ cảnh báo trùng.
- `placement`: `part_of` / `located_at`. `image1..4`. `purchase_date`, `manufactured_date`, `in_service_date`, `depreciation_years`, `warranty_start/end`, `calibration_cycle`.
- `partner` (đối tác) là trường tìm của danh sách phiếu cũ.
- Tuổi thọ và thời gian sử dụng tính khi đọc, không lưu.

**WorkOrder**
- `code` duy nhất; `status` khoá ngoại tới danh mục, code nghiệp vụ so bằng `code` (số 1–16 trong `reference-rules.md`). `system_code` của site cũ khác hẳn và trùng nhau ở 7, 8.
- `asset`, `related_assets` (M2M), `site` tính theo cây, không lưu.
- Nguồn: `repair_request`, `plan`, `time_rule`, `meter_rule`, `event_rule`, `generated_open` (sinh ở trạng thái Mở), `scheduled_for`, `source_reading`, `source_meter`, `source_event`.
- Ràng buộc DB chống sinh trùng: duy nhất `(time_rule, scheduled_for)`, `(meter_rule, source_reading)`, `(event_rule, source_event)`.
- Khoá ngoại tới bảng của phase sau được thêm bằng migration của phase đó: `repair_request` (6), `source_reading` (7), `plan`, các luật, `source_event`, `source_meter` (8).
- Xoá luật thì phiếu vẫn còn: các khoá luật dùng `SET_NULL`, `plan` dùng `PROTECT`. Người dùng quen lập luật dùng một lần rồi xoá (2.561/3.000 phiếu cũ có kế hoạch, không còn luật).
- Ràng buộc DB: `actual_end >= actual_start`, `downtime_to >= downtime_from`. Dữ liệu cũ vi phạm xử lý ở phase 11.
- `image` thêm ở phase 4 cùng form.
- Tiền: `Decimal(18,2)`; số lượng `Decimal(14,3)`. Tổng chi phí tính bằng truy vấn, không lưu.

**DowntimeHistory** – `work_order` duy nhất (đóng lại không tạo trùng), `is_void` (mở lại phiếu thì bật).

**Meter / MeterReading** – Meter: asset, name, uom, enabled, last/previous value + thời điểm, difference. Reading: meter, read_at, value, difference, notes; người nhập là `created_by`. Thứ tự là lúc nhập (khoá chính), không phải `read_at`. Xoá lần đọc thì `WorkOrder.source_reading` thành trống, phiếu còn nguyên.

**Luật**
- Trường ghi đè để trống = dùng của kế hoạch (site cũ dùng −1).
- `TimeRule`: anchor_at, frequency ≥ 1, interval_type, is_floating, periods_ahead, end_at, generate_open, next_due, last_scheduled_for (trống = chưa từng sinh), finished_at (lúc xong phiếu trước), active.
- `MeterRule`: **meter** (khoá ngoại mới), mode `every`/`when`, frequency, start_at, alarm_diff, next_value, counted_from (giá trị đã tính tới), compare `lt`/`gt`, threshold, is_floating, end_value.
  Site cũ chỉ lưu tài sản + ĐVT, không chỉ rõ thông số nào; phase 11 dò theo cặp này và liệt kê luật không xác định được.
- `EventRule`: asset, event_type.
- `GenerationLog`: loại luật, id luật, nguồn (lần đọc hoặc sự kiện), kết quả `created`/`skipped`/`failed`, lý do, phiếu, số lần thử, `counted_before` (giá trị luật đã tính tới trước phiếu này, để quay lại khi sửa lần đọc gõ nhầm). Dòng `failed` được thử lại.

## Không chuyển, không lưu
Số CMND, hộ chiếu, ngày sinh, hôn nhân, tài khoản ngân hàng, địa chỉ nhà của nhân viên: P1 không dùng tới.
