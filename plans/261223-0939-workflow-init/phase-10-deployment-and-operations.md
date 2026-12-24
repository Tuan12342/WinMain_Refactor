---
spec_id: phase-10-deployment-and-operations
status: completed
claimed_at: ""
tags: [infra]
acceptance_criteria:
  - "✅ Dựng bản production từ máy sạch chỉ bằng tài liệu hướng dẫn"
  - "✅ Đã phục hồi thành công một bản sao lưu vào DB nháp, gồm cả file đính kèm"
---

# Phase 10: Triển khai và vận hành

## Overview
Đưa bản P1 thành thứ chạy được lâu dài trên một máy chủ. Chưa biết máy chủ nào nên giữ mọi thứ trong Compose, không phụ thuộc hệ điều hành.

## Requirements
- Chạy được trên Docker của Linux và Windows. HTTPS bật được khi có tên miền hoặc chứng chỉ nội bộ.
- Khởi động lại máy thì hệ thống tự lên.

## Architecture
`nginx → web (gunicorn) → db`, `scheduler`, `backup`. `compose.prod.yaml` chồng lên `compose.yaml`.
- File đính kèm: view kiểm quyền trả `X-Accel-Redirect`, nginx phục vụ từ location `internal`.
- DB không mở cổng ra ngoài. Secret lấy từ `.env` của máy chủ hoặc Docker secret.

## Implementation Steps
1. `compose.prod.yaml`, cấu hình nginx (giới hạn dung lượng tải lên, header bảo mật, nén), `restart: unless-stopped`, giới hạn log.
2. Sao lưu hằng ngày: `pg_dump -Fc` + file đính kèm, giữ 14 bản ngày và 8 bản tuần, chép ra nơi thứ hai do người dùng chọn.
3. `scripts/restore-test.sh`: phục hồi vào DB nháp bằng `pg_restore --exit-on-error`, so số dòng các bảng chính.
4. Quy trình cập nhật: bật trang bảo trì, dừng `scheduler` (chặn ghi) → sao lưu → dựng image → migrate → kiểm `/healthz` → mở lại. Lỗi ứng dụng: chỉ quay lại image cũ. **Chỉ phục hồi DB khi migration hỏng và chưa mở lại cho người dùng**, vì phục hồi sau đó sẽ mất dữ liệu vừa nhập.
   nginx đặt `client_max_body_size 25m`: Django chỉ kiểm 20 MB sau khi đã nhận hết file.
5. Log có mã yêu cầu, không ghi mật khẩu hay nội dung form; trang trạng thái cho Quản trị: phiên bản, heartbeat, lần sao lưu cuối, dung lượng.
6. `manage.py check --deploy`, quét secret, `pip-audit`.
7. Đo tải: 10 người dùng đồng thời trên danh sách, form, cây với `seed_demo`; p95 dưới 2 giây.
8. Viết `README.md`, `docs/deployment-guide.md`, `docs/user-guide.md` (theo từng vai trò).
9. Đưa lên máy chủ thật khi người dùng đã chọn máy. Xin xác nhận trước khi thao tác.

## Nối từ phase 1
- Sau nginx mọi người chung một `REMOTE_ADDR`: phải lấy IP thật từ header do nginx đặt, chỉ tin proxy của mình. Không làm thì ai cũng khoá được tài khoản người khác bằng 5 lần nhập sai.
- Trên máy chủ phải chỉ rõ file bằng `-f` hoặc `COMPOSE_FILE`; chạy `docker compose up` trần sẽ nạp `compose.override.yaml` và bật `DEBUG`.
- Lần cài đầu cũng phải chạy `migrate`: `/healthz` vẫn trả 200 khi chưa có bảng.

## Nối từ phase 2
- Chạy `sync_roles` ngay sau mỗi lần `migrate`, cả lần cài đầu. Thiếu nó thì nhóm vai trò không có hoặc thiếu quyền trên bảng mới.

## Success Criteria
- [x] Test: hai người khác IP sau nginx không khoá lẫn nhau.
- [x] Dựng trên thư mục sạch theo tài liệu, đăng nhập được, tạo phiếu được.
- [x] `restore-test.sh` thoát mã 0, số dòng khớp.
- [x] Tạo lại toàn bộ container, dữ liệu và file còn nguyên.
- [x] `check --deploy` không cảnh báo khi bật HTTPS; file đính kèm gọi thẳng nginx bị từ chối.
- [x] Có số đo tải trong báo cáo phase.

## Kết quả
- Số đo và bằng chứng: `reports/tester-261224-2040-GH-10-phase-10.md`; review: `reports/code-reviewer-261224-2040-GH-10-phase-10.md`.
- **Bước 9 chưa làm**: chưa chọn máy chủ thật.
- Khác kế hoạch: image được dựng trước khi bật trang bảo trì, để người dùng chờ ít hơn.

## Risk Assessment
- Máy chủ không cho chạy Docker: đúng điều kiện 4 của ADR-001, hỏi sớm khi biết máy.
- Chạy HTTP trong mạng nội bộ: mật khẩu đi không mã hoá. Khuyến nghị chứng chỉ nội bộ, ghi rõ nếu người dùng chấp nhận.
