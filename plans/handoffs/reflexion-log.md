## Cook Reflexion: phase 1, nền tảng và đăng nhập (2026-12-23)

**Tốt:** test trình duyệt bắt được lỗi mà test thường không thấy (tên đảo, tiêu đề bị cắt, sidebar mất nền). Review độc lập tìm ra lỗi đăng xuất khi hết phiên.
**Chưa tốt:** ổ C: đầy giữa chừng làm Docker sập, kéo theo Atlas CMMS; không kiểm dung lượng trước khi tải image.
**Lần sau:** chạy `df -h` và xem RAM trước khi dựng image; máy 8GB nên chạy lần lượt các container nặng.

## Cook Reflexion: phase 2, tổ chức, quyền, cây tài sản (2026-12-23)

**Tốt:** bỏ thử khoá cây thì test tranh chấp đỏ, nên biết test có giá trị. Tester và reviewer độc lập tìm ra số người dùng của Site đếm sai và các lỗ của test quét phạm vi.
**Chưa tốt:** chạy test trình duyệt cùng lúc với tester, hai bên dùng chung tên DB test nên hỏng cả lượt.
**Lần sau:** mỗi lúc chỉ một tiến trình pytest; test canh lỗi phải thử với code sai trước khi tin.
