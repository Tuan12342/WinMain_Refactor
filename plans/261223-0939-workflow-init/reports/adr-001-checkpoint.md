# Điểm dừng ADR-001: phần danh sách phiếu công việc

Ngày 2026-12-23. Trạng thái: **người dùng xác nhận ngày 2026-12-24**.

**Quyết định: giữ Django + HTMX, sang phase 4.** Không có bộ lọc, kiểu nhóm, cách xem hay phần xuất Excel nào của site cũ mà HTMX không làm được. Danh sách nhanh hơn ngưỡng 2 giây nhiều lần. Phần form phiếu của trigger 1 sẽ chốt ở phase 4.

## So với site cũ

Nguồn: `discovery/site/screen-catalog.md`, mục 383, phần search view.

| Phần | Site cũ | Đã có | Còn lại |
|---|---|---|---|
| Trường tìm | 25 | 25: 23 bộ lọc, 2 ngày ở ô khoảng ngày | |
| Kiểu nhóm | 19 | 19, lồng tối đa 3 cấp | |
| Bộ lọc sẵn | 7 | 4: ngày, tuần, tháng, năm. Thêm 4 bộ của menu: Của tôi, Chưa hoàn thành, Đã hoàn thành, Quá hạn | 3 bộ theo luật thời gian, thông số, sự kiện: phase 8, vì chưa có bảng luật |
| Cách xem | danh sách, kanban, lịch, biểu đồ | đủ 4 | Kéo thả thẻ kanban: phase 4, cùng quy trình trạng thái |
| Xuất Excel | có | đúng những dòng đang lọc; ô bắt đầu bằng `=` là chữ | |
| Lưu bộ lọc, chia sẻ link | có | có; người mở link chỉ thấy phiếu trong phạm vi của mình | |
| Nhập CSV | có | xem trước, báo lỗi từng dòng, ghi tất cả hoặc không ghi gì | |

Đặc tả FR-039 ghi 20 kiểu nhóm; đếm lại trong danh mục được 19.

## Tốc độ với 5.000 phiếu

Đo trên máy phát triển, người xem thấy mọi phiếu, không có test nào chạy cùng lúc. Chỉ tính thời gian máy chủ, chưa gồm mạng và trình duyệt.

| Thao tác | Số lượt | Trung vị | p95 |
|---|---|---|---|
| Danh sách | 20 | 0,10 s | 0,13 s |
| Tìm không dấu | 20 | 0,17 s | 0,18 s |
| Nhóm 3 cấp: cấp 1 / 2 / 3 / mở phiếu | 20 mỗi cấp | 0,10 / 0,07 / 0,02 / 0,03 s | 0,13 / 0,08 / 0,02 / 0,03 s |
| Nhóm theo tài sản | 12 | 0,26 s | 0,49 s |
| Kanban | 12 | 0,18 s | 0,58 s |
| Lịch, biểu đồ | 12 | 0,04 / 0,05 s | 0,05 / 0,08 s |
| Xuất Excel cả 5.000 phiếu | 12 | 1,71 s | 3,61 s |

- Với 12 lượt, p95 chính là lượt chậm nhất.
- Xuất Excel đo lại 12 lượt nữa: 1,36 đến 2,07 s. Thời gian nằm ở việc ghi 75.000 ô, truy vấn chỉ 0,08 s. Trigger 3 nói về danh sách và cây tài sản nên không tính mục này.
- Tìm không dấu không dùng chỉ mục mà vẫn nhanh, nên chỉ mục trigram cũ đã bỏ.

## Trigger của ADR-001

| # | Trigger | Kết quả |
|---|---|---|
| 1 | Thiếu lọc, nhóm, Excel mà HTMX không đáp ứng được | Không xảy ra ở phần danh sách |
| 3 | p95 danh sách trên 2 giây | Không xảy ra. Cần đo lại với dữ liệu thật |

## Người dùng đã quyết định (2026-12-24)

1. **Phần danh sách:** xác nhận, sang phase 4.
2. **Ô tìm Người nghiệm thu, Người tạo:** chỉ hiện người có mặt trên các phiếu mà người đó xem được. Đã làm, cả khi gõ thẳng mã vào URL.

## Giới hạn đã biết

- Lịch hiện tối đa 3.000 phiếu trong khoảng đang xem, chưa báo khi bị cắt.
- DB phát triển tạo trước khi sửa dữ liệu mẫu: 2.498 phiếu mẫu đang gắn dự án của Site khác. Phiếu mới bị chặn; dữ liệu mẫu cũ chưa sửa.
