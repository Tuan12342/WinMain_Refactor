# ADR-001: Dùng Django + PostgreSQL cho web CMMS mới

- **Status:** accepted
- **Date:** 2026-12-23
- **Mode:** greenfield
- **Target:** web
- **Confidence:** low (top hai cách nhau 0,25 điểm; người dùng chọn bỏ qua spike)

## Context

Dựng lại WinMain CMMS (OpenERP 7) theo `docs/project-spec.md`. Ứng dụng nội bộ dạng yêu cầu/phản hồi: nhiều danh sách, form, phân quyền theo nút, một tác vụ nền 10 phút/lần, in PDF và xuất Excel. Quy mô admin thấy: 141 user, 3.573 tài sản, 2.999 phiếu, 26.354 vật tư. Một người làm (track `lite`), dùng lâu dài (giả định).

Cùng người dùng đang tùy biến Atlas CMMS cho VICEM ở `D:/projects/cmms`. Tôi đã đề xuất gộp; người dùng chọn làm web riêng, độc lập.

## Hard constraints

| Constraint | Source | Eliminates |
|---|---|---|
| Chạy được bằng Docker trên cả Linux và Windows, vì chưa biết máy chủ | user | (không) |
| Người vận hành duy nhất phải có kinh nghiệm: Node.js/TypeScript, ASP.NET Core, Python | user | Java Spring Boot |
| Không dùng Odoo | user | Odoo Community |
| Web riêng, độc lập với D:/projects/cmms; không chép mã Atlas CMMS (AGPLv3 hoặc giấy phép thương mại) | user + LICENSE của Atlas | Phát triển tiếp trên Atlas CMMS |

## Options considered

- **Django 5.2 LTS + HTMX (Python):** Một ngôn ngữ; có sẵn tài khoản, nhóm quyền, admin, migration. Màn hình tương tác cao phải ghép JavaScript.
- **ASP.NET Core 10 LTS + React:** Người dùng đã làm .NET; phải bảo trì hai ngôn ngữ C# và TypeScript.
- **Next.js 16 + TypeScript:** Một ngôn ngữ; phải tự ghép phân quyền và lịch chạy nền, nâng cấp thường xuyên hơn.
- Loại trước khi chấm: Odoo, Atlas CMMS, Spring Boot (xem ràng buộc).

## Scorecard

Trọng số mặc định cho một người làm, không ai ghi đè. Điểm là đánh giá, không phải số đo. Dự án mới nên không có điểm phạt chuyển đổi.

| Phương án | DX 25 | Eco 20 | Ops 20 | LLM 15 | Perf 10 | Risk 10 | Tổng |
|---|---|---|---|---|---|---|---|
| Django 5.2 LTS + HTMX (Python) | 4 | 5 | 4 | 4 | 4 | 5 | 4.30 |
| ASP.NET Core 10 LTS + React | 3 | 5 | 4 | 4 | 5 | 4 | 4.05 |
| Next.js 16 + TypeScript | 4 | 4 | 3 | 4 | 5 | 4 | 3.90 |

Chuyển 5 điểm trọng số giữa hai tiêu chí bất kỳ thì Django vẫn đứng đầu. Nhưng hạ điểm DX của Django từ 4 xuống 3 thì hòa ASP.NET (4,05).

## Decision

| Phần | Lựa chọn |
|---|---|
| Ngôn ngữ | Python 3.13 |
| Framework | Django 5.2 LTS, render phía máy chủ + HTMX |
| JavaScript | Chỉ dùng cho kanban, lịch, biểu đồ, cây; thư viện chọn khi lập kế hoạch |
| Dữ liệu | PostgreSQL 18 |
| Tác vụ nền | Lệnh quản trị Django chạy 10 phút/lần trong container riêng, cùng image |
| In và xuất | WeasyPrint (PDF), openpyxl (Excel) |
| Triển khai | Docker Compose trên một máy chủ |
| Quản lý gói | uv |

Lý do: phần nặng nhất là khung nghiệp vụ (tài khoản, nhóm quyền, form, danh sách, migration), Django có sẵn nhiều nhất và chỉ cần một ngôn ngữ. Script chuyển dữ liệu cũng viết bằng Python, dùng chung model.

## Consequences

- Dễ: phân quyền, màn hình quản trị danh mục, chuyển dữ liệu, một lần triển khai.
- Khó: màn hình tương tác cao cần JavaScript riêng. WeasyPrint cần thư viện hệ thống nên chạy trong Docker, không cài thẳng lên Windows.
- Django 5.2 hết hỗ trợ 30/04/2028, nên phải nâng lên bản LTS kế tiếp trước đó.
- Vẫn phải duy trì song song hai hệ thống CMMS.
- Đảo quyết định còn rẻ tới khi xong màn hình phiếu công việc; sau P1 thì gần như viết lại.

## Spike

Quy tắc yêu cầu spike vì cách biệt dưới 0,3. Người dùng bỏ qua ngày 23/12/2026. Bù lại: làm danh sách và form phiếu công việc sớm nhất có thể, rồi đối chiếu trigger 1.

## Revisit triggers

| # | Signal | Threshold | Action |
|---|---|---|---|
| 1 | Màn hình phiếu công việc đầu tiên | Sau khi làm xong danh sách + form phiếu: thiếu lọc, nhóm nhiều cấp hoặc xuất Excel so với đặc tả mà HTMX không đáp ứng được | Mở lại ADR, xét tách giao diện React |
| 2 | Hạn hỗ trợ Django 5.2 | Django 6.2 LTS phát hành, trước khi 5.2 hết hỗ trợ ngày 30/04/2028 | Nâng lên LTS mới; mở lại ADR nếu không nâng được |
| 3 | Tốc độ danh sách và cây tài sản | p95 trên 2 giây với đủ dữ liệu thật | Tối ưu truy vấn và chỉ mục; vẫn không đạt thì mở lại ADR |
| 4 | Ràng buộc nơi chạy | Công ty yêu cầu máy chủ không cho chạy Docker | Mở lại ADR phần triển khai |

## Sources

- Hạn hỗ trợ: https://endoflife.date/django, /dotnet, /nextjs, /postgresql, /python (tra ngày 23/12/2026)
