# Soát giao diện theo Web Interface Guidelines, 2026-12-28

> ⚠️ deterministic scan unavailable (công cụ quét không hỗ trợ Windows). Đã tìm bằng bảng kiểm: không có gradient, viền nhấn một bên, bóng phát sáng, hiệu ứng nảy, chữ dưới 12px.

Điểm lúc soát, trước khi sửa: 14/20 (tiếp cận 3, tốc độ 3, token 3, đáp ứng 2, mẫu xấu 3). Không có P0, P1. Chưa chấm lại sau khi sửa.

## Đã sửa
- Mã phiếu bị cắt trên đường dẫn ở 375px; vùng bấm của đường dẫn trên điện thoại quá thấp.
- Bảng vật tư ở cột trái: tiêu đề xuống dòng, các cột tiền thấy đủ ở 1366px, cột nút đứng yên; form thêm dòng không còn bị cắt ngang.
- Thiếu `h2` giữa tên phiếu và các mục; thiếu `aria-current="page"` ở đường dẫn.
- Tab đang chọn của trang chi tiết nằm ngoài màn hình trên điện thoại.
- Màu số đếm "Quá hạn" ghi mã trực tiếp trong `list-frame.css`.
- Có từ trước: ô chọn cao 38px trên điện thoại, nay 44px; thanh nút dính đáy che ô đang focus.

## Có từ trước, chưa sửa (ngoài phạm vi)
- P2: rời form phiếu khi chưa lưu không có cảnh báo.
- P2: thông báo lỗi (không gửi được email, không sinh được phiếu) dùng chung kiểu tự tắt sau 4 giây, trái quy ước "toast chỉ báo đã lưu".
- P3: CSS nạp nối tiếp qua `@import`; ảnh phiếu không khai kích thước; phân trang trong nhóm là thẻ `a`; HTMX đang tải không có dấu hiệu.
- P3: vài màu trạng thái ghi trực tiếp trong `lists.css`, `planning.css`, `meters.css`, `components.css`, `order-form.css`.

## Giữ nguyên theo kế hoạch
- Nút "Xoá phiếu…" ở cuối cột trái, nên dưới 992px nó nằm trước Tóm tắt.
