# Nghiên cứu: tác vụ nền, xuất file, đọc dữ liệu cũ

Ngày 23/12/2026. [V] = đã tra trong ngày, còn lại UNVERIFIED. Phiên chính ghi lại từ báo cáo của tác nhân.

- **Phiên bản [V]:** Django 5.2.20, psycopg 3.3.10 (LGPL-3.0), WeasyPrint 70.0, openpyxl 3.1.5, dateutil 4.0.0, PostgreSQL 18.7. `latest` nay là 19, phải ghim 18.
- **Tác vụ:** vòng lặp Python + `Event.wait(600)` + SIGTERM; `pg_try_advisory_xact_lock`; healthcheck theo tuổi file heartbeat (< 25 phút). Compose không tự khởi động lại container unhealthy.
- **Chống trùng:** ràng buộc duy nhất + `select_for_update(skip_locked=True)`; chỉ cấp số khi thật sự thêm dòng.
- **Lặp kỳ:** `anchor + relativedelta(months=n*k)`, không cộng dồn từ kỳ trước.
- **Số phiếu:** bảng đếm có khoá, không dùng sequence.
- **WeasyPrint** [V]: gói `libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`, font kèm `@font-face`. https://doc.courtbouillon.org/weasyprint/stable/first_steps.html
- **openpyxl** [V]: `write_only=True`; ô chữ đặt `data_type="s"`, bỏ ký tự không hợp lệ.
- **PostgreSQL 18** [V]: gắn volume ở `/var/lib/postgresql`. https://hub.docker.com/_/postgres
- **Sao lưu:** `pg_dump -Fc`, thử phục hồi vào DB nháp, sao lưu cả file đính kèm.
- **Site cũ:** NULL đọc thành `False` [V]; `active_test: False` để lấy cả bản ghi ngưng dùng [V]; many2one là `[id, tên]`; phân trang theo `id > cuối`.
- **Lệnh được phép:** `search, search_count, read, fields_get, name_get`. Cấm `default_get`, `create/write/unlink/copy`, `onchange_*`, nút, wizard, `report`, `export_data` (tạo dòng `ir.model.data` [V]).
- **Đăng nhập** [V]: `LoginRequiredMiddleware` sau `AuthenticationMiddleware`; cờ đổi mật khẩu phải có trước migration đầu; HTMX nhận `HX-Redirect`.
- **File đính kèm:** view kiểm quyền trả `X-Accel-Redirect` tới location `internal` của nginx.
