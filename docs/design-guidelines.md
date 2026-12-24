# Hướng dẫn giao diện: Web CMMS

## Context
- Chế độ: Operate (`enterprise-workbench`). Nguồn: `plans/261223-0939-workflow-init/brainstorm/decision-handoff.json`.
- Người dùng (A = giả định, suy từ nhóm quyền site cũ, chưa phỏng vấn): nhân viên sản xuất gửi yêu cầu; nhân viên bảo trì thực hiện phiếu; trưởng nhóm, quản lý kiểm tra và duyệt; quản lý tài sản; lãnh đạo xem báo cáo.
- Ngôn ngữ: tiếng Việt, `lang="vi"`, trái sang phải. Ngày `dd-mm-yyyy`, phân cách nghìn `,`, tiền VND, giờ Asia/Ho_Chi_Minh.
- Thiết bị: máy tính Windows là chính (A). Danh sách và form phiếu, gửi yêu cầu, nhập thông số phải dùng được ở 375px.
- Từ vựng: giữ nhãn của site cũ (Phiếu công việc, Người giải quyết, Người nghiệm thu, Loại lỗi/Mảng bảo trì).

## Quy ước tương tác
- Thứ tự nút: nút chính trước, Huỷ sau (quen với Windows). Mỗi màn hình một nút chính.
- Nút là động từ + đối tượng: "Xác nhận đóng phiếu", không dùng "OK".
- Nút nguy hiểm (`btn-danger`): Huỷ phiếu, Trở về nháp, Xoá. Hộp thoại nêu hậu quả, focus ở nút an toàn.
- Lỗi nhập liệu hiện cạnh ô. Lỗi chặn thao tác là thông báo cố định đầu form. Toast chỉ báo đã lưu.

## Direction contract (chỉ cho người phát triển)
THESIS: bàn làm việc của người bảo trì, việc cần làm hiện trước số liệu; không mở đầu bằng dãy thẻ KPI.
OWN-WORLD: nền sáng, bảng dày, viền mảnh, màu chỉ dành cho trạng thái.
STORY: mở lên biết ngay phiếu nào của mình, phiếu nào quá hạn, bước tiếp theo là gì.
FIRST VIEWPORT: thanh lọc một hàng, bảng chiếm phần còn lại; trên form phiếu là mã, trạng thái và nút hành động.
FORM: danh sách → chi tiết nhiều tab, giống site cũ để người dùng không phải học lại.
FINISH: soát bằng `/web-design-guidelines` trước khi xong mỗi phase có giao diện.

## Layer 1: Stack
- Tabler (Bootstrap 5) + HTMX 2, template Django. File tĩnh chép vào `static/third_party/`, không build Node, không gọi CDN.
- JS riêng chỉ cho: ô chọn (Tom Select), kéo thả (SortableJS), lịch (FullCalendar bản MIT), biểu đồ (ECharts).
- Không dùng `hx-on`, JS viết thẳng trong HTML, hay bộ lọc trigger: CSP chặn.

## Layer 2: Token
- Đặt trong `static/css/app.css` bằng biến CSS của Tabler. Màu chính `#0F62FE`; nền `#F4F4F4`; chữ `#161616`.
- Font: IBM Plex Sans chép kèm (có bộ chữ tiếng Việt), dự phòng `system-ui`. Kiểm với "Ưỡng, Nghiệm, Để, Quỹ". Dãy số dùng `tabular-nums`.
- Bảng cỡ 14px, hàng cao 36px; form cỡ 14px; tiêu đề trang 20px.

| Trạng thái phiếu | Kiểu badge |
|---|---|
| 2, 4 (chờ kiểm tra), 15 | xanh dương nhạt |
| 1, 12 (mở) | xanh lá nhạt |
| 6 (đang thực hiện) | xanh dương đậm |
| 9, 16 (chờ duyệt đóng), 10, 11, 3 | vàng |
| 13, 14 (bị từ chối) | cam |
| 7 / 8 | xám đậm / xám viền |

| Tình trạng yêu cầu | Kiểu badge |
|---|---|
| Bản nháp | xám nhạt |
| Yêu cầu mới, chờ duyệt | xanh dương nhạt |
| Chờ thực hiện | xanh lá nhạt |
| Đang thực hiện (chỉ dữ liệu cũ) | xanh dương đậm |
| Đã hoàn thành / Đã huỷ | xám đậm / xám viền |

Quá hạn là badge riêng có chữ "Quá hạn", màu đỏ hoặc tím theo `reference-rules.md` mục 4 của kế hoạch P1.

## Layer 3: Mẫu màn hình
- **Khung**: sidebar trái theo nhóm menu cũ (Bảng làm việc, Tài sản, Bảo trì, Quản lý sử dụng, Tiện ích, Báo cáo, Cấu hình); mục không có quyền thì ẩn; dưới 992px thu thành menu trượt.
- **Danh sách**: ô tìm + chip bộ lọc + Nhóm theo + khoảng ngày + bộ lọc đã lưu + Xuất Excel. Tiêu đề bảng dính. Trạng thái lọc nằm trong URL.
- **Bộ lọc nâng cao và Nhóm theo**: nằm trong khối gập, không tự mở khi đang lọc vì chip đã nêu điều kiện.
- **Form phiếu**: đầu trang gồm mã, tên, badge trạng thái, các nút đúng trạng thái và quyền, nút ít dùng vào menu "Khác". Dưới là tab: Tổng quát, Hoàn thành, Công việc, Vật tư, Chi phí khác, Thông số, Tài liệu, Email. Trao đổi ở cuối.
- **Trường bị khoá**: hiện dạng chữ, không dùng ô xám.
- **Dưới 768px**: danh sách phiếu thành hàng hai dòng (mã + trạng thái, tên + hạn); nút hành động chính dính đáy.

| Trạng thái | Cách hiện |
|---|---|
| Trống | Câu nói rõ vì sao trống + nút tạo nếu có quyền; do lọc thì có "Xoá bộ lọc" |
| Đang tải | Khung mờ tại vùng được thay, sau 200ms; nút đang gửi bị khoá |
| Lỗi | Thông báo + "Thử lại"; dữ liệu đang nhập còn nguyên |
| Thành công | Toast 4 giây, cập nhật tại chỗ |
| Không có quyền | Ẩn nút; gõ thẳng URL của Site khác thì trả 404 |

## Khả năng tiếp cận
Tương phản chữ 4.5:1; mọi thao tác dùng được bằng bàn phím, kể cả kanban (menu chuyển trạng thái thay cho kéo); focus thấy rõ; HTMX thay nội dung thì giữ focus; vùng thông báo `aria-live`; vùng bấm 24px, trên điện thoại 44px.

## Đã loại
- shadcn/ui, MUI: cần React, trái ADR-001. Tailwind + daisyUI: thêm bước build.
- Dashboard thẻ KPI ở trang chủ: không giúp việc hằng ngày.

## Tiêu chí kiểm
- Từ trang chủ tới phiếu của mình không quá 2 lần bấm; gửi yêu cầu sửa chữa trên điện thoại không cuộn ngang.
- axe không có lỗi mức serious/critical ở các màn hình chính.
