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

---

# Điểm dừng ADR-001: phần form phiếu công việc

Ngày 2026-12-24. Trạng thái: **người dùng đã xác nhận ngày 2026-12-24**.

**Đề xuất: giữ Django + HTMX.** Ba phần khó nhất của form đều làm được, không cần framework giao diện khác.

| Phần cần chứng minh | Kết quả | Bằng chứng |
|---|---|---|
| Form nhiều tab, trường khoá theo trạng thái | Làm được. Trường khoá hiện thành chữ; máy chủ bỏ qua giá trị gửi lên | `test_field_locks_matrix`, `test_server_ignores_values_sent_for_locked_fields` (15 trạng thái) |
| Sửa dòng con tại chỗ | Làm được bằng HTMX: chọn vật tư thì điền sẵn giá, ĐVT; tổng tiền đổi ngay | `test_lines_are_edited_in_place` trên trình duyệt |
| Kéo thả thẻ kanban | Làm được bằng SortableJS. Sai trạng thái thì thẻ quay về, kèm lý do; bàn phím dùng menu trên thẻ | `test_board_moves_cards_by_drag_and_by_menu`, `test_refused_card_returns_with_the_reason` |

## Khác với thiết kế ban đầu

- Không có tab Tài liệu riêng: file đính kèm nằm ở khối Trao đổi cuối trang, có khoá theo trạng thái.
- Lưu dòng con là lưu ngay, tách khỏi nút Lưu phiếu.
- `generation_enabled` của Cấu hình chung để tới phase 8, khi có luật sinh phiếu đọc nó.

## Quyết định của người dùng (2026-12-24)

1. Giữ Django + HTMX cho phần form, đóng phase 4.
2. Đồng ý cả năm giả định 6 đến 10 ở `reference-rules.md` mục 6.

## Kiểm tra (2026-12-24)

- `scripts/check.sh`: 8/8 mục đạt. Trình duyệt thật: 37 đạt, 1 bỏ qua (kéo bằng chuột ở bề ngang điện thoại).
- Review độc lập 8,1/10, không có lỗi nghiêm trọng. Đã sửa cả 8 cảnh báo; điểm này chấm trước khi sửa.
- Ảnh màn hình ở bề ngang 1366 và 375: `reports/ui-verify/`. Bộ dò thiết kế không chạy được trên máy này (exit 3).

## Giới hạn đã biết

- Email gửi ngay trong lúc xử lý yêu cầu. Máy chủ thư treo thì người bấm chờ khoảng 10 giây; nên chuyển sang tác vụ nền trước khi bật email.
- Ảnh tải lên kèm một lần chuyển trạng thái bị từ chối vẫn nằm lại trên đĩa.
