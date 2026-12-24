# Đối chiếu trường của mẫu in, báo cáo (SC-004)

Nguồn: `discovery/site/report-templates/`. Cột cuối là nơi lấy dữ liệu ở web mới; "ghi tay" nghĩa là mẫu gốc cũng để trống cho người ta viết. Test giữ các cột này: `tests/reports/`.

## Phần chung của M1–M5

| Trường trên mẫu gốc | Web mới |
|---|---|
| Logo VICEM Bút Sơn | `static/img/report-logo.png`, tách từ mẫu gốc |
| Tên mẫu, Ký hiệu, Lần ban hành | `apps/reports/definitions.py`, `periodic.py`, `maintenance_sheet.html`; M3 lần ban hành "1", các mẫu khác "01" như gốc |
| Ngày ban hành | Ghi tay (mẫu gốc để trống) |
| Trang | Excel: chân trang "Trang x/y"; M1: đầu trang có tổng số trang, chân trang "Trang x/y" |

## M1 · Phiếu thực hiện bảo trì (`report_work_order.odt`, PDF)

| Trường | Web mới |
|---|---|
| Tên công việc / Mã công việc | `WorkOrder.name` / `code` |
| Người thực hiện | `assignee.name` |
| Ngày hoàn thành | Ghi tay |
| Tài sản / Vị trí lắp đặt | `asset.name` / `asset.parent_name` |
| Thời gian thực hiện (h) | Ghi tay |
| Thời gian dự kiến (h) | `WorkOrder.planned_hours` |
| Ngày thực hiện (dự kiến) | `planned_end`, có giờ, như mẫu gốc |
| Mô tả chung / Chi tiết | `overview` / `description` |
| Bảng công việc: STT, Nội dung thực hiện, Chi tiết công việc | số thứ tự, `task.name`, `WorkOrderTask.description` |
| Bảng công việc: Thời gian dự kiến, Thời gian thực tế, Người giải quyết | `estimate_hours`, `actual_hours`, `assignee.name` |
| Bảng công việc: Kết quả (Y/N) | Ghi tay |
| Bảng vật tư: STT, Vật tư, SL dự kiến, SL thực tế, ĐVT | số thứ tự, `part.name`, `quantity`, `actual_quantity`, `uom` |
| Hai dòng trống cuối mỗi bảng | Có |
| Kết quả: Đã xong, Chưa xong; Ghi chú; Ngày, tháng, năm | Ghi tay |
| Ký: Trưởng BP. Bảo trì, Đơn vị quản lý thiết bị, Đơn vị thực hiện bảo trì | Có |
| Ngày in | Lúc bấm in |

## M2 · Phiếu bảo dưỡng định kỳ (`report_wizard_merge_work_orders.ods`, Excel)

| Trường | Web mới |
|---|---|
| Tên công việc, Mã công việc, Tài sản, Vị trí lắp đặt, Người giải quyết | `name`, `code`, `asset.name`, `asset.parent_name`, `assignee.name` |
| Ngày bắt đầu dự kiến, bắt đầu thực tế, kết thúc thực tế | `planned_start`, `actual_start`, `actual_end` |
| Công việc định kỳ, Nội dung, Thời gian dự kiến, thực tế, Người giải quyết | `task.name`, `description`, `estimate_hours`, `actual_hours`, `assignee` của từng dòng công việc |
| Công việc đột xuất, Nội dung, Mã c. việc, Ngày bđ dự kiến, Người giải quyết | `name`, `overview`, `code`, `planned_start`, `assignee` của phiếu được chọn kèm |
| Kết quả (cả hai bảng) | Ghi tay (mẫu gốc không gắn dữ liệu) |
| Vật tư, WO Code, SL dự kiến, SL thực tế, Đơn vị | Vật tư của phiếu định kỳ và mọi phiếu kèm |
| Ghi chú; ba ô ký | Ghi tay |

## M3, M4, M5 (Excel)

Cả ba có Từ ngày, Đến ngày; các điều kiện lọc khác đã nhập cũng được in ra.

| Cột | M3 | M4 | M5 | Web mới |
|---|---|---|---|---|
| Mã CV | x | x | x | `code` |
| Tên Công Việc | x | x | x | `name` |
| Nội Dung Công Việc | x | x | x | `overview` |
| Ghi chú hoàn thành công việc | | x | | `completion_notes` |
| Tài Sản | x | x | x | `asset.name` |
| Vị Trí Lắp Đặt | x | x | x | `asset.parent_name` |
| Trạng Thái | x | x | x | `status` |
| Ngày Tới Hạn | x | | x | `planned_end`; M5 khác mẫu gốc, xem KB-10 |
| Loại Công Việc | x | x | x | `maintenance_type` |
| Số Giờ Ước Tính | x | | x | `planned_hours` |
| Độ Ưu Tiên | | x | | `priority` |
| Tiến Độ (%) | | x | | `progress` |
| Ngày BĐ, KT Dự Kiến | | x | | `planned_start`, `planned_end` |
| Ngày BĐ, KT Thực Tế | | x | | `actual_start`, `actual_end` |
| Người Thực Hiện (mẫu gốc gõ nhầm "Thực Hiên") | x | | x | `assignee.name` |
| Người Giải Quyết | | x | | `assignee.name` |
| Người Phê Duyệt | | x | x | `approver` |
| Chi Phí Ước Tính, Chi Phí Thực Tế | x | x | x | `with_costs()` |
| Dòng Tổng của hai cột chi phí | x | x | x | cộng trong DB |
| Ký: Duyệt, Đơn vị sử dụng, Đơn vị bảo trì, Người lập; Ngày, Tháng, Năm | | x | | Ghi tay |

## Báo cáo tuổi thọ thiết bị (`equipment_time_duration.ods`, Excel)

| Trường | Web mới |
|---|---|
| Quốc hiệu, tiêu ngữ | Có |
| Logo | Logo VICEM; mẫu gốc dùng logo một bệnh viện, xem KB-11 |
| Khoa/phòng | Tài sản cha đã chọn |
| Ngày báo cáo | Ngày xuất file |
| Tuổi thọ từ, đến (năm) | Điều kiện lọc; để trống thì không in |
| STT, Tên thiết bị, Mã, Serial, Xuất xứ, Loại | số thứ tự, `name`, `code`, `serial`, `origin`, `category` |
| Chi phí | `with_total_cost()`: chi phí thực tế của mọi phiếu gắn trực tiếp |
| Nguồn cung cấp | `supplier`; site cũ đọc trường "Mục Đích Sử Dụng", không có trong dữ liệu mới |
| Thời gian sử dụng / Tuổi thọ | `usage_duration` / `life_duration`, dạng `năm.tháng` |
| Vị trí lắp đặt | `parent_name` |

## Chưa dựng

`report_work_order_periodic.ods` gần giống M2 nhưng không có ký hiệu. Hỏi khi nghiệm thu.
