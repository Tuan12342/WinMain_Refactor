---
title: "Tách phiếu tồn và Bảng kế hoạch tuần"
description: "Đưa phiếu chưa đóng của web cũ sang mục riêng, rồi thêm một màn hình để xưởng lập, duyệt, làm và đóng việc của cả tuần."
status: in-progress
priority: P1
effort: "5 phase: 1 nhỏ, 1 lớn, 3 vừa"
branch: "feat/weekly-plan-and-legacy-backlog"
tags: [feature, backend, frontend, database]
created: 2026-12-28
test_framework: "pytest"
test_flags: ["-n", "auto"]
---

# Tách phiếu tồn và Bảng kế hoạch tuần

## Overview

Nguồn: [báo cáo brainstorm](../261223-0939-workflow-init/reports/brainstorm-261228-1332-usability-weekly-plan.md) (FR-WK-1..10, FR-OLD-1..2, FR-EZ-1). Giữ Django + HTMX + Tabler.

Hai kết quả: danh sách phiếu lại có nghĩa (Quá hạn không còn 929 phiếu cũ), và một xưởng lập xong việc của tuần trên một màn hình thay cho giấy và Zalo.

## Phases

| # | Phase | FR | Cỡ | Cần xong trước | Trạng thái |
|---|---|---|---|---|---|
| 1 | [Tách phiếu tồn, sửa Chờ tôi duyệt](phase-01-legacy-backlog-and-awaiting-me.md) | OLD-1, 2; EZ-1 | Nhỏ | Giao diện mới (`bde1779`) | Completed |
| – | **Điểm dừng: quan sát người dùng** (xem dưới) | | | 1 | |
| 2 | [Dữ liệu tuần và khai báo xưởng](phase-02-week-data-and-workshops.md) | nền cho WK | Vừa | Điểm dừng | Pending |
| 3 | [Màn hình lập tuần](phase-03-week-drafting-board.md) | WK-1..5 | Lớn | 2 | Pending |
| 4 | [Gửi duyệt, duyệt, phát sinh](phase-04-submit-and-approve.md) | WK-6, 7 | Vừa | 3 | Pending |
| 5 | [Tích xong, đóng loạt, in, tài liệu](phase-05-complete-close-print.md) | WK-8..10 | Vừa | 4 | Pending |

Không làm lần này: FR-EZ-2, 3, 4; tự đoán thiết bị; nhắn Zalo; kéo thả; Gantt; kéo phiếu tồn vào tuần.

## Điểm dừng sau phase 1

Phase 1 đứng một mình được. Không bắt đầu phase 2 khi chưa có:

1. Ghi chép xem 2-3 người lập kế hoạch tuần thật, kèm bản giấy tuần gần nhất.
2. Trả lời: người lập có quyền "Thêm phiếu" không; danh sách nút xưởng trên cây; tuần có bắt đầu từ thứ Hai không.
3. Phòng quản lý bảo trì đồng ý bỏ hai bước kiểm tra giữa (việc này do bạn hỏi).
4. Soát lại FR-WK theo ghi chép; có khác thì sửa phase 2-5 trước.

## Global Constraints

- Quyền: xem = `workorders.view_workorder`; lập, sửa, gửi = `workorders.add_workorder`; duyệt mở, trả lại = `accounts.wo_open`; tích xong = `accounts.wo_start` và `accounts.wo_request_close`; đóng, từ chối đóng = `accounts.wo_close`. Không thêm quyền lẻ.
- Mọi dữ liệu bắt đầu từ `visible_to(user)`; ngoài phạm vi trả 404. Thao tác nhiều dòng kiểm từng dòng ở máy chủ, dòng không làm được phải nêu lý do.
- Đổi trạng thái phiếu chỉ qua `transitions.apply`. Tạo phiếu chỉ qua `create_work_order`.
- Thứ tự khoá: cây tài sản → `WeekPlan` → phiếu → bộ đếm.
- Migration phải để bản mã liền trước còn chạy được: cột mới có `db_default`.
- Không đổi `unfinished()`, báo cáo, sinh phiếu theo kế hoạch bảo trì.
- CSP cấm script, style nội tuyến. File mã dưới 200 dòng. Không triển khai trong kế hoạch này; xong thì hỏi.

**Thứ tự ưu tiên khi làm:** `plan.md` và phần viết tay của phase đứng trên thư mục `design/` và mọi khối `AUTO-UI-...`. Hai thứ đó do công cụ tự sinh, còn ghi màu `#0F62FE` và dải KPI, trái với hướng đã khoá: bỏ qua.

## Quyết định

Bạn chốt 2026-12-28: xưởng là nút được quản trị đánh dấu trên cây tài sản; bỏ hai bước giữa; dùng quyền phiếu đang có; có điểm dừng.

Tôi tự chọn, đổi được trước khi làm phase tương ứng:

- **Trạng thái nằm ở từng dòng, không ở tuần.** "Gửi cả tuần" là gửi mọi dòng nháp. Nhờ vậy việc phát sinh chờ duyệt riêng mà không cần luồng thứ hai.
- **Việc chưa xong chép sang tuần sau vẫn là phiếu cũ.** Khi duyệt, hạn của phiếu dời tới cuối tuần mới và ghi nhật ký. Tạo phiếu mới thì phiếu cũ nằm lại trong Quá hạn mãi, đúng lỗi phase 1 đang dọn.
- **"Chờ tôi duyệt" gồm cả phiếu chưa ghi người nghiệm thu**, nếu không thì chẳng ai thấy chúng.
- **Thao tác cả tuần không gửi email từng phiếu**: 10 việc sẽ thành 10 thư mỗi người.
- **Loại bảo trì của phiếu tuần là "Định kỳ"**, giống phiếu do kế hoạch sinh ra.

## Cấu trúc giao diện

Theo `docs/design-guidelines.md` (Hướng B đã khoá), không thêm màu hay loại lớp phủ.

- **Điều hướng**: Bảo trì › Kế hoạch tuần (mục đầu nhóm); Cấu hình › Xưởng lập kế hoạch tuần. `/weekly/` mở tuần này của xưởng xem gần nhất.
- **Màn hình**: bảng tuần; trang dán nhiều dòng; danh sách và form xưởng (quản trị); bản in PDF.
- **Bố cục bảng tuần**: `h1` xưởng và khoảng ngày; nút tuần trước, tuần này, tuần sau; một nút chính theo tình huống; bảng việc; dòng nhập ở cuối; Trao đổi dưới cùng.
- **Nút chính** (chỉ một, lấy cái đầu tiên áp dụng được): "Duyệt N việc" → "Đóng N việc đã chọn" → "Gửi duyệt N việc".
- **Luồng**: nhập dòng → gửi → duyệt → tích xong → đóng. Lùi: rút lại, trả lại, từ chối đóng.
- **Trạng thái**: chưa có xưởng, tuần trống, đang gửi, mất mạng (chữ đang gõ còn nguyên), lỗi từng dòng, chỉ xem.
- **Đáp ứng**: từ 768px là bảng; dưới 768px mỗi việc là một khối, vùng bấm 44px.
- **Tiếp cận**: dùng hết bằng bàn phím; thêm dòng xong con trỏ về ô Thiết bị; kết quả báo qua `aria-live`.
- **Đã loại**: thêm thao tác hàng loạt vào danh sách phiếu (nhập vẫn chậm); dùng lại Kế hoạch bảo trì và luật thời gian (dành cho việc lặp lại, sửa là phải duyệt lại).

## Dependencies

- Giao diện mới đã commit (`bde1779`) nhưng chưa gộp vào `main`. Gộp trước, hoặc tạo nhánh mới từ `feat/ui-redesign-vicem-brand`; phase 1 sửa đúng các file đó.
- Docker Desktop cho test và e2e.

## Test Strategy

pytest trên PostgreSQL thật; Playwright + axe ở 1366×768 và 375×812; không giả lập.

| Tiêu chí | Kiểm bằng | Đạt khi | Phase |
|---|---|---|---|
| SC-OLD-1 | `test_backlog_leaves_working_lists` | Quá hạn chỉ còn phiếu không phải tồn; tổng Tất cả không đổi | 1 |
| SC-WK-1 | Thử với người thật, bấm giờ | Người mới lập 10 việc trong 5 phút | Sau 5 |
| SC-WK-2 | e2e `test_approve_and_close_click_counts` | Duyệt 10 việc: 2 lần bấm; đóng 10 việc: tối đa 12 | 5 |
| SC-WK-3 | `test_approved_orders_are_complete`, `test_weekly_orders_in_reports` | Phiếu đủ thiết bị, hai người, hạn; M3, M5 đếm đúng | 4, 5 |
| SC-WK-4 | e2e ở 375px | Không cuộn ngang; thêm và tích xong một việc được | 3, 5 |
| SC-USE-1 | Đếm tay trên bản giấy của xưởng thử | Từ 80% việc có trên web sau 2 tuần | Sau 5 |

Không kiểm tự động: SC-WK-1 và SC-USE-1 cần người thật; tốc độ trên mạng nhà máy. Dễ hỏng: tab phiếu và ô trang chủ (phase 1), nạp dữ liệu cũ, xoá phiếu, chuyển vị trí tài sản. Mỗi thứ có test trong phase tương ứng.

## Còn mở

1. Ba câu hỏi ở điểm dừng.
2. "Số giờ ước tính" ở M3 tính từ hai ngày dự kiến nên việc tuần hiện nhiều giờ. Phiếu từ kế hoạch hiện cũng vậy; kế hoạch này không sửa.
