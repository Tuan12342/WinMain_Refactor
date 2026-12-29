---
title: "Màn hình đăng nhập theo bố cục MISA AMIS"
description: "Thay giao diện trang đăng nhập; không đổi cách xác thực, khoá tài khoản, URL, dữ liệu."
status: completed
priority: P3
effort: "1 phase, nhỏ"
branch: "feat/login-screen"
tags: [frontend]
created: 2026-12-28
---

# Màn hình đăng nhập theo bố cục MISA AMIS

Bản mẫu người dùng đã duyệt 2026-12-28: [visuals/amis/index.html](visuals/amis/index.html), trạng thái lỗi: [error.html](visuals/amis/error.html). Giữ màu xanh dương `#1f5fe0` riêng cho trang này; bên trong phần mềm vẫn xanh cổ vịt.

## Đã chốt
- Bố cục theo AMIS; cảnh nền và mô hình nhà máy tự dựng, không dùng hình hay logo của MISA.
- Không có mã QR, đăng nhập Google/Apple/Microsoft, đăng ký. Quên mật khẩu vẫn nhờ quản trị.
- Đã loại: 16 bản mẫu trước (A đến O và `final/`) vì màu và ô đăng nhập chưa đạt.

## Ràng buộc
- CSP chỉ cho tài nguyên cùng nguồn: không `<style>`, `style=""`, JS viết thẳng trong HTML. JS nút xem mật khẩu nằm ở `static/js/login.js`.
- Trang lỗi 400/403/404/500 dùng chung `centered.html` với đăng nhập: không được đổi.
- Không sửa `report-logo.png` (file Excel và phiếu in đang dùng). Thêm file logo nền trong riêng.
- Tắt JS vẫn đăng nhập được: nút xem mật khẩu chỉ hiện khi có JS.
- Thư mục chính đang có phiên khác làm kế hoạch tuần. Làm trong git worktree riêng, tách từ `feat/ui-redesign-vicem-brand` (`bde1779`, bản đang chạy thật) để triển khai độc lập được.

## Việc cần làm
1. `static/img/login/`: `backdrop.jpg` (từ `render/scene-5.jpg`), `plant-model.jpg` (`scene-6.jpg`), `logo.png` (`logo-transparent.png`). Tổng khoảng 250 KB.
2. `static/css/login.css`, chỉ nạp ở trang đăng nhập, mọi quy tắc gói trong `.login-page`. Màu là biến ở đầu file.
3. `templates/accounts/login.html` kế thừa thẳng `skeleton.html`. Giữ `csrf_token`, ô ẩn `next`, `form_errors.html`, id và tên ô của Django.
4. `static/js/login.js`: nút xem mật khẩu; khoá nút và ghi "Đang đăng nhập…" khi gửi, mở lại ở sự kiện `pageshow` để bấm Quay lại không bị kẹt.
5. Test:
   - `tests/e2e/test_login_flow.py`: tiêu đề nay là "Chào mừng bạn!". `get_by_label("Mật khẩu")` sẽ trùng nhãn "Hiện mật khẩu" nên phải dùng `exact=True`; tìm và sửa mọi chỗ khác cùng kiểu.
   - Thêm e2e: bấm xem rồi ẩn mật khẩu; đăng nhập được bằng phím Enter; tắt JS vẫn đăng nhập được.
6. Tài liệu: `docs/design-guidelines.md` ghi ngoại lệ màu của trang đăng nhập và file logo nền trong.

## Tiêu chí hoàn thành
- [ ] Khớp bản mẫu ở 1366×768 và 375×812, cả lúc nhập sai và lúc bị khoá tạm.
- [ ] Không cuộn ngang từ 375 đến 1920px; axe không có lỗi serious/critical; console không báo lỗi CSP.
- [ ] Trang lỗi 403/404/500 không đổi.
- [ ] Đăng nhập sai, khoá tạm, đổi mật khẩu lần đầu, chuyển tới trang `next` chạy như cũ.
- [ ] `scripts/check.sh` và e2e đạt.

## Rủi ro
| Rủi ro | Mức | Xử lý |
|---|---|---|
| Đổi màu đột ngột sau khi đăng nhập | Thấp | Người dùng đã biết và chọn; đổi được bằng biến màu |
| Ảnh nền tải chậm ở mạng yếu | Thấp | Có màu nền thay thế, form hiện trước ảnh |
| Đụng việc của phiên khác | Vừa | Worktree và nhánh riêng |

Triển khai không nằm trong kế hoạch này: xong thì hỏi trước.

## Thay đổi 2026-12-28 (sau khi duyệt)
Người dùng đưa ảnh nhà máy lúc chạng vạng (`hero_twilight_teal`). Ảnh này thay cảnh nền và mô hình tự dựng; màu về xanh cổ vịt chung của ứng dụng cho khớp ảnh. Các dòng về xanh dương, `scene-5`, `scene-6`, `plant-model.jpg` ở trên không còn áp dụng.

Chỉnh tiếp: người dùng muốn ảnh làm nền phủ kín. Bỏ khung ảnh bên phải; thẻ đăng nhập lệch trái trên ảnh.

Chốt cuối: thẻ đăng nhập lệch phải.

Đã triển khai web thật 2026-12-29, phiên bản `fbfa70f`.
