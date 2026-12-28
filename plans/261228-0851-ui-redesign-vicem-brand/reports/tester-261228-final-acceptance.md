# Nghiệm thu cuối: thiết kế lại giao diện (2026-12-28)

**Kết luận: CHƯA ĐẠT.** E2E đạt, `scripts/check.sh` lỗi 1 test pytest.

## Kết quả

| Phần | Đạt | Lỗi | Bỏ qua |
|---|---|---|---|
| e2e a (admin, asset, login, meter, status) | 36 | 0 | 0 |
| e2e b (plan, report, work_order_form) | 27 | 0 | 1 (kéo thả bằng chuột trên mobile, đúng dự kiến) |
| e2e e (repair_request, stock, work_order_list) | 28 | 0 | 0 |
| pytest trong check.sh | 1783 | 1 | 0 |

E2E chạy trên bản chụp `snap-final`. So `apps config static templates tests` với cây làm việc (bỏ khác biệt CRLF, pycache): không khác.

## check.sh (mã thoát 1)

```
ĐẠT  ruff
ĐẠT  mypy
ĐẠT  migrations
ĐẠT  lockfile
ĐẠT  production
ĐẠT  pip-audit
ĐẠT  gitleaks
LỖI  pytest
FAILED tests/catalogs/test_catalog_screens.py::test_index_and_menu_follow_permissions
=========== 1 failed, 1783 passed, 130 warnings in 338.94s (0:05:38) ===========
Chưa gồm test trình duyệt: docker compose --profile e2e run --rm e2e pytest -m e2e
```

## Lỗi

`tests/catalogs/test_catalog_screens.py:105`: `assert page.count('aria-current="page"') == 1`, thực tế 2 (trang `/catalogs/employees/`).

Nguyên nhân (đọc mã, không chạy lại): `templates/base.html` có đường dẫn (breadcrumb) mới, dòng 43 gắn `aria-current="page"` khi `nav_current.is_here`; mục menu bên (dòng 25/30) cũng gắn. Bản HEAD chỉ có ở menu. Test không bị sửa trong nhánh.

Cần người phát triển chọn (chưa sửa): giữ cả hai dấu và đổi test cho chỉ đếm trong menu, hoặc bỏ `aria-current` ở breadcrumb.

## SC-UI-1..6

| Tiêu chí | Test | Kết quả |
|---|---|---|
| SC-UI-1 | `test_work_order_table_fits_the_screen` (desktop) | Đạt |
| SC-UI-2 | `test_closed_menu_fits_the_screen` (desktop) | Đạt |
| SC-UI-3 | `assert_page_ok`; `test_first_order_is_visible_on_phone` (mobile) | Đạt |
| SC-UI-4 | `test_my_order_is_two_clicks_from_home` | Đạt |
| SC-UI-5 | toàn bộ e2e + `check.sh` | **KHÔNG ĐẠT** (1 test pytest; e2e và axe đạt) |
| SC-UI-6 | `test_tab_counts_match_rows` | Đạt |

Tiêu chí nào cũng có test và test đã chạy. Log dùng `-q` nên không in tên từng test đạt: suy ra từ việc cả file đã chạy, không lỗi, chỉ bỏ qua 1 test kéo thả.

## Câu hỏi còn mở
- Breadcrumb có cần `aria-current="page"` không?

## Chạy lại sau khi sửa (phiên chính, 2026-12-28)

- Test `test_index_and_menu_follow_permissions` nay chỉ đếm mục sáng trong menu, vì đường dẫn cũng đánh dấu trang hiện tại. `bash scripts/check.sh` chạy lại: mọi mục đạt, thoát mã 0.
- Sau đó sửa `static/js/kanban.js` (số trên tab và dòng tổng sau khi chuyển thẻ) và thêm test ô nhập thuộc tab. Chạy lại phần liên quan: 21 test `test_progress.py` đạt; e2e bảng Kanban 5 đạt, 1 bỏ qua; ruff, mypy sạch. Chạy lại toàn bộ e2e trên mã cuối: 91 đạt, 1 bỏ qua (kéo thả chuột trên điện thoại).
