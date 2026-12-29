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
- Đặt trong `static/css/tokens.css`, ghi đè biến của Tabler. Màu chính `#12606E` (xanh cổ vịt), liên kết `#0A6B80`, nền `#F3F5F5`, chữ `#161616`, menu trái `#14262E` với mục đang mở `#F0D99A`. File CSS khác dùng biến, chỉ màu trạng thái trong `records.css` và màu đi theo ảnh nền trong `login.css` ghi mã trực tiếp.
- Vàng của logo chỉ dùng trên nền tối của menu; trên nền trắng không đủ tương phản cho chữ.
- Logo `static/img/report-logo.png` có nền trắng, chỉ đặt trên nền trắng. Trang đăng nhập dùng bản nền trong `static/img/login/logo.png`.
- Trang đăng nhập: ảnh nhà máy do người dùng đưa 2026-12-28 phủ kín màn hình, thẻ trắng lệch phải (màn hình dọc thì ở giữa). `static/img/login/backdrop.jpg` là ảnh đó nới thêm bên phải, `backdrop-phone.jpg` là ảnh gốc khổ dọc.
- Màu liên kết gần màu chữ, nên liên kết nằm giữa câu phải gạch chân.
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
- **Khung**: menu trái tối màu, mỗi nhóm là một `<details>` gập được, nhóm của trang đang mở thì mở sẵn; chỉ nhóm có biểu tượng. Mục không có quyền thì ẩn; dưới 992px thu thành menu trượt. Thanh trên có đường dẫn (nhóm › mục › bản ghi); tiêu đề `h1` và nút của trang nằm chung một hàng ở đầu nội dung.
- **Bảng làm việc**: từ 992px xếp cụm ba ô, ô đầu ở cột rộng và cao bằng hai ô bên phải. Thứ tự đọc là thứ tự người dùng xếp.
- **Danh sách**: một khung gồm tab, hàng lọc, bảng, phân trang. Cách xem, nút thêm và menu "Xuất, nhập" ở đầu trang. Tiêu đề bảng dính. Trạng thái lọc nằm trong URL.
- **Tab của danh sách** (`quick_tabs`): là các preset hay dùng, kèm số dòng theo đúng bộ lọc và phạm vi Site đang xem. Bấm tab chỉ thay tab, giữ các điều kiện khác. Danh sách không khai thì không có tab.
- **Bảng phiếu** (`table_columns`): 6 cột, tên phiếu và tài sản chung một ô hai dòng, vừa khung ở 1366px. File Excel vẫn đủ cột (`columns`).
- **Ô lọc hiện sẵn** (`inline_filters`): Trạng thái và Người giải quyết; khi đó khoảng ngày nằm trong khối gập.
- **Bộ lọc nâng cao và Nhóm theo**: nằm trong khối gập, không tự mở khi đang lọc vì chip đã nêu điều kiện.
- **Form phiếu**: đầu trang gồm tên, badge trạng thái, các nút đúng trạng thái và quyền, nút ít dùng vào menu "Khác"; mã nằm ở đường dẫn. Dưới là thanh tiến trình 5 bước (chỉ để xem, phiếu đã huỷ không có), rồi hai cột: các tab Tổng quát, Hoàn thành, Công việc, Vật tư, Chi phí khác, Thông số, Email bên trái; Tóm tắt và Trao đổi bên phải. Dưới 992px xếp một cột theo thứ tự đó.
- **Các trang chi tiết khác** (yêu cầu, kế hoạch, tài sản, thông số): một cột, Trao đổi ở cuối.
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
- Hướng A (chỉ đổi màu) và Hướng C (menu ngang) khi làm mới giao diện 2026-12-28; bản mẫu ở `plans/261223-0939-workflow-init/visuals/ui-redesign-3-directions-mockup.html`.

## Tiêu chí kiểm
- Từ trang chủ tới phiếu của mình không quá 2 lần bấm; gửi yêu cầu sửa chữa trên điện thoại không cuộn ngang.
- axe không có lỗi mức serious/critical ở các màn hình chính.
