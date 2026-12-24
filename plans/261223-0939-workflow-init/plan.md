---
title: "P1 Web CMMS"
description: "Web CMMS mới bằng Django + HTMX: Site và phân quyền, tài sản, yêu cầu sửa chữa, phiếu công việc, kế hoạch, thông số, báo cáo."
status: in-progress
priority: P1
effort: "11 phase: 2 lớn, 7 vừa, 2 nhỏ"
branch: "main"
tags: [feature, backend, frontend, database, auth]
created: 2026-12-23
test_framework: "pytest"
test_flags: ["-n", "auto"]
---

# P1 Web CMMS

## Overview

Dựng lại phần P1 của WinMain CMMS theo `docs/project-spec.md`. Tính năng và quy tắc giống site cũ, trừ các điểm trong [khác biệt có chủ ý](reference-rules.md#5-khác-biệt-có-chủ-ý).
Công nghệ theo ADR-001: Python 3.13, Django 5.2 LTS, HTMX 2, PostgreSQL 18, Docker Compose, uv. Giao diện: Tabler (chốt 23/12/2026).

Đọc trước khi làm: [data-model.md](data-model.md) · [reference-rules.md](reference-rules.md) (quyền, trạng thái, khoá trường) · [test-strategy.md](test-strategy.md) · `docs/design-guidelines.md`.

## Phases

| # | Phase | FR | Cỡ | Cần xong trước | Trạng thái |
|---|---|---|---|---|---|
| 1 | [Nền tảng và đăng nhập](phase-01-foundation-and-login.md) | – | Vừa | – | Completed |
| 2 | [Tổ chức, quyền, cây tài sản, Site](phase-02-organization-permissions-asset-tree.md) | 001, 002, 010, 011, 074 | Vừa | 1 | Completed |
| 3 | [Khung danh sách và trao đổi](phase-03-shared-list-framework-and-chatter.md) + **chốt HTMX: danh sách** | 070, 071, 030, 039 | Lớn | 2 | Completed |
| 4 | [Phiếu công việc](phase-04-work-orders.md) + **chốt HTMX: form** | 031–038, 072 | Lớn | 3 | Completed |
| 5 | [Màn hình tài sản](phase-05-asset-screens.md) | 012–016 | Vừa | 4 | Completed |
| 6 | [Yêu cầu sửa chữa](phase-06-repair-requests.md) | 020–024 | Nhỏ | 4 | Completed |
| 7 | [Thông số vận hành](phase-07-meters.md) | 050, 051 | Nhỏ | 4 | Completed |
| 8 | [Kế hoạch và sinh phiếu](phase-08-maintenance-plans-and-generation.md) | 040–046 | Vừa | 5, 7 | Completed |
| 9 | [Báo cáo, in, bảng làm việc](phase-09-reports-print-dashboard.md) | 060–062, 073 | Vừa | 4, 5 | Completed |
| 10 | [Triển khai và vận hành](phase-10-deployment-and-operations.md) | – | Vừa | 6, 8, 9 | Completed (chưa lên máy chủ thật) |
| 11 | [Chuyển dữ liệu cũ](phase-11-legacy-data-migration.md) | SC-002 | Vừa | 10 + bạn đăng nhập site cũ | Pending |

Phase 5, 6, 7 không phụ thuộc nhau. Một người làm thì theo thứ tự số.

**Hai điểm dừng:** cuối phase 3 chốt phần danh sách (lọc, nhóm nhiều cấp, xuất Excel), cuối phase 4 chốt phần form. HTMX không đáp ứng được đặc tả thì dừng, mở lại ADR-001.

## Ngoài phạm vi P1

- P2: quản lý vật tư, BOM, dự án, thư viện tài liệu đầy đủ. P1 chỉ có bảng tối thiểu để chọn.
- P3: chi tiết hiệu chuẩn, bảo hành, báo cáo phân tích sự cố, nhóm email. FR-015 liệt kê tab hiệu chuẩn và bảo hành, nhưng bảng phạm vi xếp vào P3 và site cũ có 0 bản ghi, nên P1 chỉ làm các ô ngày trên form tài sản.
- Đa ngôn ngữ (chỉ tiếng Việt), trừ tồn kho (FR-038), ứng dụng di động riêng.

## Dependencies

- Bạn đăng nhập site cũ bằng admin: chỉ chặn phase 11.
- Máy chủ chạy thật: chỉ chặn bước đưa lên máy chủ ở phase 10.
- Docker Desktop trên máy phát triển: đã có (26.1.1, Compose 2.27).

## Test Strategy

- pytest trên PostgreSQL 18 thật trong Docker, không dùng SQLite. Playwright cho các luồng chính.
- Mỗi FR có test mang mã FR; test cách ly Site chạy cho mọi màn hình và mọi endpoint.
- Chi tiết và phần chưa kiểm được: [test-strategy.md](test-strategy.md).

## Red Team Review

23/12/2026, hai tác nhân, bốn góc nhìn (bảo mật, sự cố, giả định, phạm vi). 20 phát hiện: 5 nghiêm trọng, 12 cao, 3 vừa. Bạn chọn sửa hết. Phiên chính đã kiểm lại bằng chứng gốc của mã trạng thái, luật 3008–3011, nguồn gốc phiếu và quyền Sự kiện.

| # | Mức | Phát hiện | Sửa ở |
|---|---|---|---|
| 1 | Nghiêm trọng | Nhầm id với `system_code` của trạng thái | data-model, reference-rules §2, phase 2, 11 |
| 2 | Nghiêm trọng | Duyệt lần đầu có thể không sinh phiếu | phase 8 |
| 3 | Nghiêm trọng | Luật động dừng hẳn khi phiếu bị huỷ | phase 8 |
| 4 | Nghiêm trọng | Khoá chéo làm mất phiếu cảnh báo vượt ngưỡng | phase 4, 7, 8 |
| 5 | Nghiêm trọng | Lần nạp cuối ghi đè dữ liệu mới hoặc hỏng cả lượt | phase 11 |
| 6 | Cao | Thứ tự nạp làm đứt liên kết của phiếu (cả hai cùng nêu) | phase 11 |
| 7 | Cao | Lộ tài sản liên quan của Site khác | phase 2, 4 |
| 8 | Cao | POST, CSV nhận id của Site khác | phase 2 |
| 9 | Cao | Sửa luật đã duyệt để vượt quyền duyệt | phase 8, KB-08 |
| 10 | Cao | `/healthz` gộp bộ định thời, dễ phục hồi DB nhầm | phase 8, 10 |
| 11 | Cao | Tắt `scheduler` không chặn được luật thông số | phase 8, 11 |
| 12 | Cao | Khoá cây nhưng dùng `path` cũ | phase 2, 5 |
| 13 | Cao | 85% phiếu có kế hoạch, không còn luật | data-model, phase 8 |
| 14 | Cao | Phụ thuộc giữa các phase sai | bảng Phases, phase 3, 5–8 |
| 15 | Cao | SC-001 không thể đạt như đã viết | đặc tả, test-strategy, phase 11 |
| 16 | Cao | Chuyển luật thông số có thể tắt hàng loạt | phase 11 |
| 17 | Vừa | Phiếu huỷ nằm mãi trong Quá hạn | KB-07 |
| 18 | Vừa | Nhiều FR thiếu test có tên | phase 3, 4, 8, 9 |
| 19 | Vừa | Quy mô thử quá lớn, chốt HTMX quá muộn | phase 3, 4, 10 |

Phát hiện 6 gộp hai phát hiện trùng nhau.

## Validation Log

### Phiên 1, 23/12/2026
- Phản biện: sửa hết.
- Kế hoạch tuần: lập luật dùng một lần rồi xoá → giữ phiếu và liên kết kế hoạch khi xoá luật.
- SC-001: đổi thành ba mức nghiệm thu.
- Phiếu huỷ: bỏ khỏi Chưa hoàn thành và Quá hạn (KB-07).
- Huỷ phiếu: đóng yêu cầu liên quan.
- Vượt ngưỡng khi còn phiếu mở: không tạo thêm.
- Lỡ nhiều kỳ: một phiếu cho kỳ gần nhất.
- Sửa lịch, ngưỡng của kế hoạch đã duyệt: về chưa duyệt (KB-08).
