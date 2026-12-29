# Làm mới giao diện theo nhận diện ViCem Bút Sơn

Ngày: 2026-12-28. Trạng thái: người dùng đã chốt hướng, chưa làm.
Bản mẫu: `../visuals/ui-redesign-3-directions-mockup.html` (mở bằng trình duyệt, chọn "Hướng B"). Dữ liệu trong bản mẫu là bịa.

## Vấn đề

Xem ảnh e2e ở 1366px và 375px:

| Chỗ | Hiện trạng |
|---|---|
| Menu trái | Trên 30 mục mở hết, phải cuộn mới thấy Tài sản, Kho, Báo cáo, Cấu hình. Trang dài thì menu trôi mất, còn khoảng trắng |
| Danh sách phiếu | 15 cột, tràn ngang; hạn hoàn thành nằm ngoài màn hình. Nhiều cột chỉ có dấu "–" |
| Nút | Hai nút xanh đậm cùng lúc (Thêm phiếu, Tìm). Nút có dải màu chuyển của Tabler, lệch với phần còn lại |
| Danh sách ở 375px | Công cụ và bộ lọc chiếm hơn nửa màn hình đầu |
| Chi tiết phiếu | Trao đổi nằm cuối trang dài; không thấy phiếu đang ở bước nào |
| Trang chủ, đăng nhập | Nhiều khoảng trống, không có dấu hiệu của ViCem |

## Quyết định (người dùng chốt 2026-12-28)

- **chosen_direction**: B, nhận diện ViCem. Menu trái nền tối, logo vàng, nút xanh cổ vịt.
- **Phạm vi**: phần vỏ cho toàn app; bố cục trang chủ, khung danh sách, chi tiết phiếu, đăng nhập. Trang khác chỉ nhận vỏ mới.
- **Bảng phiếu**: hàng hai dòng.
- **stack_choice**: giữ Tabler + HTMX, không build Node (ADR-001). Không cài gói từ repo ui-ux-pro-max-skill; chỉ dùng bộ quy tắc.
- **Không đổi**: quy tắc nghiệp vụ, quyền, dữ liệu, URL, nhãn trạng thái.

## Yêu cầu

- **FR-UI-1** Token mới trong `app.css`: chính `#12606E`, đậm `#0C4A56`, liên kết `#0A6B80`, nền `#F3F5F5`, menu `#14262E`, mục đang chọn chữ `#F0D99A` trên `#24414C`. Nút phẳng, không dải màu. Chữ giữ IBM Plex Sans.
- **FR-UI-2** Menu gập theo nhóm, tự mở nhóm của trang đang xem, đứng yên khi cuộn. Không có JS vẫn mở được (`<details>`). Dưới 992px vẫn là menu trượt.
- **FR-UI-3** Năm mục Của tôi, Chưa hoàn thành, Đã hoàn thành, Quá hạn, Theo ngày rời menu, thành tab trên danh sách phiếu. Còn một mục "Phiếu công việc".
- **FR-UI-4** Danh sách: tab lọc nhanh, một hàng tìm và lọc, bảng, cùng nằm trong một khung. Xuất Excel và Nhập CSV gộp vào một menu. Mỗi màn hình một nút chính, đứng trước.
- **FR-UI-5** Bảng phiếu: Mã; Tên + tài sản; Trạng thái; Người giải quyết; Hạn + số ngày trễ; Ưu tiên. Các cột còn lại vẫn có trong file Excel và trong chi tiết phiếu.
- **FR-UI-6** Chi tiết phiếu: đường dẫn, tên, nút hành động, thanh tiến trình, form nhiều tab bên trái, Tóm tắt và Trao đổi bên phải. Dưới 992px về một cột.
- **FR-UI-7** Trang chủ: vẫn là các ô người dùng tự ghim, đổi cách xếp thành cột rộng và cột hẹp. Không thêm dãy thẻ KPI.
- **FR-UI-8** Đăng nhập có logo ViCem.

### Thanh tiến trình

| Bước | Mã trạng thái |
|---|---|
| Kiểm tra | 2, 4 |
| Duyệt mở | 15 |
| Thực hiện | 1, 12, 13, 6, 3, 10, 11, 14 |
| Duyệt đóng | 16, 9 |
| Hoàn thành | 7 |

Phiếu huỷ (8) không có thanh, chỉ có badge. Badge với đúng nhãn gốc luôn hiện cạnh tên phiếu, vì 5 bước không nói hết 15 trạng thái (ví dụ 14 là bị từ chối đóng).

## Ràng buộc phải giữ

- Màu dòng cố định (`reference-rules.md` mục 4): xanh dương, xanh lá, đỏ, tím, luôn kèm chữ. Bản mẫu mới vẽ dòng đỏ.
- Quy ước nút: nút chính trước, Huỷ sau.
- CSP chặn style nội tuyến.
- Biểu đồ đọc màu từ `--tblr-primary` nên tự đổi theo. Màu ghi cứng còn ở `app`, `calendar`, `dashboard`, `list-toolbar`, `meters`, `records`, `selects` (.css); chuyển thành token, trừ màu trạng thái.

## Khả năng tiếp cận

Đã tính tương phản: nút 7.2, liên kết 6.1, chữ menu 11.3, mục đang chọn 7.8, chữ phụ 5.8. Viền focus xanh trên menu tối chỉ đạt 2.2, nên trong menu dùng vàng `#F0D99A` (11.2).

## Soát theo vai

| Vai | Điểm cần giữ |
|---|---|
| Người dùng cuối | Nhân viên bảo trì mất mục "Của tôi" trong menu: ô "Việc của tôi" ở trang chủ và tab phải thay được. Ghi vào `user-guide.md` |
| Vận hành | Bản thật đang chạy từ 2026-12-25. Triển khai là bước riêng, hỏi trước |
| Bảo mật | Số đếm trên tab phải đi qua đúng bộ lọc Site như danh sách, nếu không sẽ lộ số phiếu của Site khác |
| YAGNI | Không làm chế độ tối, ô tìm kiếm chung, tuỳ chọn cột |

## Rủi ro

| Rủi ro | Điểm | Cách giảm |
|---|---|---|
| Số đếm trên tab thêm tới 6 truy vấn mỗi lần mở | 2×2=4 | Đo trên dữ liệu thật. Chậm thì chỉ đếm Của tôi và Quá hạn |
| Khung danh sách dùng chung, sửa cho phiếu làm lệch danh sách khác | 2×2=4 | Hàng hai dòng khai báo theo từng danh sách; chụp lại mọi danh sách |
| Test bám tên menu, tiêu đề, chữ "Bộ lọc và nhóm" | 3×1=3 | Sửa test cùng thay đổi, không bỏ kiểm tra |
| Bộ lọc sẵn hiện cộng dồn; tab phải thay nhau | 2×2=4 | Bấm tab thì thay preset; bộ lọc đã lưu có nhiều preset vẫn chạy và hiện chip |

## Tiêu chí nghiệm thu

- **SC-UI-1** Ở 1366px, danh sách phiếu thấy đủ 6 cột, không cuộn ngang.
- **SC-UI-2** Ở 1366×768, thấy đủ mọi nhóm menu khi không có nhóm nào mở.
- **SC-UI-3** Ở 375px, không trang nào cuộn ngang; danh sách phiếu thấy ít nhất một phiếu trong màn hình đầu.
- **SC-UI-4** Từ trang chủ tới phiếu của mình không quá 2 lần bấm.
- **SC-UI-5** axe không có lỗi serious/critical ở các màn hình chính; toàn bộ test và e2e đạt.
- **SC-UI-6** Người dùng của Site A thấy số trên tab đúng bằng số dòng trong danh sách.

## Đã loại

- A, tinh chỉnh bản hiện tại: ít rủi ro nhất nhưng ít thay đổi nhất.
- C, menu ngang: 8 nhóm khó xếp ở màn hình hẹp, người dùng phải làm quen lại.

## Bỏ qua có lý do

- Nghiên cứu người dùng: không phỏng vấn ai; dựa trên vai trò trong `docs/design-guidelines.md`.
- Gợi ý tự động của công cụ `search.py`: xếp nhầm sản phẩm này vào bán hàng (giỏ hàng, thanh toán) nên không dùng.
- `decision-handoff.json` không sửa vì đang giữ quyết định của P1.

## Còn mở

1. Ô ngày hiện `mm/dd/yyyy` trong ảnh e2e, trái với `dd-mm-yyyy` của đặc tả. Ô ngày gốc theo ngôn ngữ trình duyệt; máy cài tiếng Việt có thể đã đúng. Cần xem trên máy người dùng trước khi quyết định.
2. Logo chỉ có bản nền trắng (`static/img/report-logo.png`). Có bản trong suốt hoặc SVG từ ViCem thì đẹp hơn.
