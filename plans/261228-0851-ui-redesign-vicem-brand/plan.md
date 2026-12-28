---
title: "Làm mới giao diện theo nhận diện ViCem"
description: "Vỏ ứng dụng, khung danh sách, chi tiết phiếu, trang chủ và đăng nhập theo hướng B; không đổi nghiệp vụ, quyền, dữ liệu, URL."
status: completed
priority: P2
effort: "4 phase: 1 lớn, 3 vừa"
branch: "feat/ui-redesign-vicem-brand"
tags: [feature, frontend]
created: 2026-12-28
test_framework: "pytest"
test_flags: ["-n", "auto"]
---

# Làm mới giao diện theo nhận diện ViCem

## Overview

Nguồn: [báo cáo brainstorm](../261223-0939-workflow-init/reports/brainstorm-261228-0845-ui-redesign-vicem-brand.md) (FR-UI-1..8, SC-UI-1..6) và [bản mẫu](../261223-0939-workflow-init/visuals/ui-redesign-3-directions-mockup.html), chọn "Hướng B". Chữ trong báo cáo và bản mẫu lệch nhau thì theo mục "Đã chốt khi lập kế hoạch".

Giữ Tabler + HTMX, không build Node (ADR-001). Không có migration.

## Phases

| # | Phase | FR | Cỡ | Cần xong trước | Trạng thái |
|---|---|---|---|---|---|
| 1 | [Token, vỏ, menu, đăng nhập](phase-01-tokens-shell-login.md) | UI-1, 2, 8 | Vừa | – | Pending |
| 2 | [Khung danh sách và danh sách phiếu](phase-02-list-frame-and-work-order-list.md) | UI-3, 4, 5 | Lớn | 1 | Pending |
| 3 | [Chi tiết phiếu](phase-03-work-order-detail.md) | UI-6 | Vừa | 1, 2 (dùng `due_note`) | Pending |
| 4 | [Trang chủ, soát toàn app, tài liệu](phase-04-home-sweep-docs.md) | UI-7 | Vừa | 2, 3 | Pending |

Làm trên nhánh mới `feat/ui-redesign-vicem-brand`. Năm mục phiếu trong menu chỉ bỏ ở phase 2, cùng lúc có tab, để không lúc nào mất lối vào.

**Thứ tự ưu tiên khi làm:** `plan.md` và phần viết tay của các phase đứng trên thư mục `design/` và mọi khối `AUTO-UI-...`. Hai thứ đó do công cụ tự sinh, còn ghi màu xanh cũ `#0F62FE` và dải thẻ KPI, trái với quyết định đã chốt. Thấy khối `AUTO-UI-...` trong phase thì bỏ qua.

## Global Constraints

- Màu: chính `#12606E`, đậm `#0C4A56`, liên kết `#0A6B80`, nền `#F3F5F5`, menu `#14262E`, mục đang chọn chữ `#F0D99A` trên `#24414C`, focus trong menu `#F0D99A`.
- Màu trạng thái và màu dòng (xanh dương, xanh lá, đỏ, tím) giữ nguyên, luôn kèm chữ.
- Không đổi quy tắc nghiệp vụ, quyền, dữ liệu, URL, nhãn trạng thái, cột trong file Excel.
- CSP cấm style và script nội tuyến; nút chính đứng trước, Huỷ sau.
- File mới dưới 200 dòng. File CSS đang quá 200 dòng thì tách phần mới ra, không viết dồn thêm.
- Bản thật đang chạy từ 2026-12-25: kế hoạch này **không gồm triển khai**; làm xong thì hỏi.

## Đã chốt khi lập kế hoạch (bạn chọn 2026-12-28)

- **Tab phiếu**: Tất cả, Của tôi, Chưa hoàn thành, Đã hoàn thành, Quá hạn, Chờ tôi duyệt, Theo ngày. "Chờ tôi duyệt" chỉ hiện với người có quyền duyệt.
- **Hàng lọc của phiếu**: ô tìm, Trạng thái, Người giải quyết. Khoảng ngày của phiếu nằm trong "Bộ lọc và nhóm". Danh sách khác vẫn hiện sẵn khoảng ngày.

Tôi tự chọn, sửa được nếu không hợp ý:

- Số trên tab tính theo bộ lọc đang bật, vì bấm tab giữ nguyên các bộ lọc khác. Nhờ vậy số luôn bằng số dòng sẽ thấy.
- Các số đếm gộp trong một câu truy vấn thay cho sáu.
- Dòng hai của cột Hạn ghi "Quá hạn 2 ngày" thay cho "Trễ 2 ngày", để giữ chữ "Quá hạn" mà quy tắc màu yêu cầu.
- Trang chủ có nút "Gửi yêu cầu" cho người có quyền gửi, như bản mẫu.

## Cấu trúc giao diện

- **Điều hướng**: menu trái 8 nhóm; đường dẫn "Nhóm › Mục" trên thanh đầu; danh sách → chi tiết.
- **Màn hình đổi bố cục**: đăng nhập (và các trang đứng riêng), trang chủ, mọi danh sách dùng khung chung, chi tiết phiếu. Màn hình khác chỉ nhận vỏ mới.
- **Lớp phủ**: menu trượt dưới 992px, menu thả của nút, hộp hỏi lại, toast. Không thêm loại nào.
- **Luồng chính**: trang chủ → "Việc của tôi" → phiếu; menu → Phiếu công việc → tab → phiếu → nút chuyển trạng thái.
- **Trạng thái trống, đang tải, lỗi, thành công, khoá**: giữ như `docs/design-guidelines.md`; chỉ thêm câu trống khi đang ở một tab (phase 2).
- **Đáp ứng**: ≥992px có menu cố định và hai cột; dưới 992px một cột; dưới 768px danh sách thành khối.
- **Hướng đã loại**: A (tinh chỉnh bản cũ), C (menu ngang). Lý do ở báo cáo.

## Dependencies

- Docker Desktop để chạy test và e2e.
- Không chặn: logo nền trong suốt hoặc SVG từ ViCem. Chưa có thì đặt `report-logo.png` trên nền trắng.

## Test Strategy

pytest trên PostgreSQL thật; Playwright + axe ở 1366×768 và 375×812, không giả lập dữ liệu.

| Tiêu chí | Kiểm bằng | Đạt khi | Phase |
|---|---|---|---|
| SC-UI-1 | e2e `test_work_order_table_fits_the_screen` | 1366px: 6 tiêu đề cột nằm trong khung, `.table-scroll.is-main` có `scrollWidth <= clientWidth` | 2 |
| SC-UI-2 | e2e `test_closed_menu_fits_the_screen` | 1366×768, quản trị kiêm quản lý: đủ 8 dòng cấp một trong màn hình, menu không cuộn | 1 |
| SC-UI-3 | `assert_page_ok` ở mọi trang; e2e `test_first_order_is_visible_on_phone` | 375px: không cuộn ngang; đáy của phiếu đầu tiên ≤ 812px | 2, 4 |
| SC-UI-4 | e2e `test_my_order_is_two_clicks_from_home` | 2 lần bấm từ `/` tới trang phiếu, đi qua "Việc của tôi" | 4 |
| SC-UI-5 | Toàn bộ e2e, `scripts/check.sh` | Tất cả đạt, axe không có serious/critical | mọi phase |
| SC-UI-6 | pytest `test_tab_counts_match_rows` | Với mỗi tab, số trên tab bằng `total` sau khi bấm; không tính phiếu Site B | 2 |

Không kiểm tự động: màu và bố cục có đẹp không (xem ảnh trước và sau bằng mắt), trình duyệt khác Chromium.
Dễ hỏng: danh sách khác dùng chung khung, bộ lọc đã lưu nhiều điều kiện, form phiếu báo lỗi ở tab đang ẩn. Mỗi thứ có test ở phase tương ứng.

## Còn mở

1. Ô ngày hiện `mm/dd/yyyy` trong ảnh e2e. Cần xem trên máy người dùng; không nằm trong kế hoạch này.
