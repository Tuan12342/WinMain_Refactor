# Review phase 4: Phiếu công việc

Ngày 2026-12-24. Chỉ đọc: không chạy pytest, không sửa mã, không ghi DB.

**Điểm: 8,1/10. PASS, 0 Critical, 8 Warning, 11 Suggestion.** Nên sửa W1 đến W4 trước khi commit.

## Phạm vi

- So với `HEAD` (6ce52f8), gồm cả file chưa theo dõi. 135 đường dẫn = 100 đã đọc + 35 bỏ qua (danh sách ở cuối).
- Cách kiểm: đọc mã. W1, S1 và nội dung nhật ký của W3 có chạy thử bằng `manage.py shell` (chỉ đọc). Phần PostgreSQL của W2 **chưa tái hiện**.

## Critical

Không có.

## Warning

### W1. Lưu lại sau báo "người khác vừa sửa" có thể xoá trắng dữ liệu
`apps/workorders/views.py:104-105`, `:115-126`

- **Tình huống:** A mở phiếu ở trạng thái 1, lúc đó ngày dừng máy, thời gian sửa và ô tự động liên kết đang khoá nên không có ô nhập. B bấm "Thực hiện bảo trì" (sang 6), các ô này mở khoá. A bấm Lưu và bị báo cũ. Trang hiện lại bằng dữ liệu A gửi: các ô vừa mở khoá **trống**, kèm `version` mới. A bấm Lưu lần nữa thì ngày dừng máy, thời gian sửa bị xoá và ô liên kết bị tắt; lúc đóng phiếu sẽ không có lịch sử dừng máy.
- Câu báo có kể tên các ô, nhưng gọi đó là "dữ liệu bạn đang nhập", nên người dùng dễ bỏ qua.
- **Đã kiểm:** dựng form trong bộ nhớ, bốn ô ra `None`/`False` và nằm trong `changed_data`.
- **Chiều ngược lại:** ô A đã nhập mà nay bị khoá thì mất im lặng, dù câu báo nói "còn nguyên".
- **Sửa:** gửi kèm mã trạng thái lúc mở trang. Nếu trạng thái đã đổi, điền giá trị đang lưu cho các ô thuộc `locked_fields(trạng thái cũ)` trước khi hiện lại, và nêu tên các ô vừa bị khoá.

### W2. Hai người thao tác cùng lúc: người sau nhận 404 hoặc 500
`apps/workorders/services.py:68`; `line_views.py:42-45`, `:91`, `:125`, `:147`; `board.py:66-71`

- **Tình huống:** hai người cùng bấm chuyển trạng thái một phiếu. Truy vấn khoá có `INNER JOIN` bảng trạng thái và tài sản. Người sau chờ khoá; khi được cấp, PostgreSQL kiểm lại dòng phiếu mới với dòng trạng thái **cũ**, phép nối sai nên dòng bị loại, và `.get()` ném `DoesNotExist`.
- **Hậu quả:** form phiếu trả 404 và mất dữ liệu đang nhập; kanban và dòng con trả 500. Dữ liệu trong DB không hỏng.
- **Mức chắc chắn:** đã xác nhận câu SQL có join, và `line_views`, `board` không bắt `DoesNotExist`. Hành vi kiểm lại sau khi chờ khoá là suy từ cách PostgreSQL xử lý READ COMMITTED, **chưa tái hiện**.
- **Sửa:** khoá trước bằng `WorkOrder.objects.select_for_update().get(pk=pk)` không join, rồi đọc lại bằng `visible_to(user).select_related(...)`. Bắt `DoesNotExist` trong `OrderPartView` và `CardMoveView`. Thêm test hai kết nối thật.

### W3. Nhật ký lộ tên tài sản, dự án của Site khác
`apps/workorders/changes.py:16`, `:25`

- **Tình huống:** người thấy cả hai Site đổi tài sản của phiếu nháp từ Site A sang Site B. Nhật ký ghi `Tài sản: <đường dẫn đầy đủ ở Site A> → ...`; tên dự án cũ cũng vậy. Người chỉ thuộc Site B mở phiếu là đọc được.
- `related_assets` đã được che đúng vì lý do này, nhưng `asset` và `project` thì chưa.
- **Sửa:** khi tài sản mới nằm ngoài Site cũ, chỉ ghi "Đã đổi tài sản", "Đã đổi dự án", không kèm giá trị cũ. Thêm test.

### W4. Bấm "Gửi email thông báo" làm mất dữ liệu chưa lưu và gửi sai người
`templates/workorders/detail.html:77-84`, `apps/workorders/views.py:157-167`

- **Tình huống:** ở tab Email, chọn thêm người nhận rồi bấm ngay nút gửi bên dưới. Nút thuộc form khác nên lựa chọn không được gửi đi. Thư tới danh sách **cũ**, trang tải lại, mọi ô chưa lưu trên cả phiếu đều mất, và toast vẫn báo "Đã gửi email cho N người".
- **Sửa:** cho nút này thành một `action` của `order-form` (lưu xong rồi gửi sau commit). Cách nhẹ hơn: khoá nút khi form có thay đổi và ghi "Lưu phiếu trước khi gửi".

### W5. Sửa nguyên nhân, giải pháp sau khi đóng thì Lịch sử dừng máy vẫn hiện bản cũ
`apps/workorders/downtime.py:32-46`, `apps/workorders/field_locks.py:27`

- **Tình huống:** đóng phiếu rồi mới bổ sung "Nguyên nhân" (ô này không bao giờ khoá). Màn hình Lịch sử dừng máy, nhóm theo nguyên nhân và Excel vẫn dùng bản chép lúc đóng.
- **Sửa:** khi lưu phiếu ở trạng thái 7 mà `cause` hoặc `solution` đổi, cập nhật luôn dòng `DowntimeHistory` còn hiệu lực. Nếu cố ý giữ bản lúc đóng thì ghi vào `reference-rules.md`.

### W6. Chọn lại danh mục trên dòng con làm mất kiểm tra "người khác vừa sửa"
`apps/workorders/line_views.py:113-117`

- **Tình huống:** A mở dòng vật tư để sửa. B sửa số lượng dòng đó và lưu. A đổi vật tư: nhánh `fill` chạy trước khi so `line_version`, rồi trả form mang phiên bản mới nhất. A bấm Lưu thì đè mất số lượng của B mà không có cảnh báo.
- **Sửa:** chuyển phần so `line_version` lên trước nhánh `fill`.

### W7. Email vẫn gửi cho người đã nghỉ hoặc không còn thấy Site
`apps/workorders/notifications.py:34-41`

- **Tình huống:** người nghiệm thu bị khoá tài khoản hoặc bị gỡ khỏi Site. Form cố ý giữ giá trị đang có, nên mỗi lần đổi trạng thái họ vẫn nhận mã phiếu, đường dẫn tài sản và phần tổng quan. Nhân viên có `active=False` cũng vậy.
- **Sửa:** bỏ nhân viên không còn làm việc, người nghiệm thu có `is_active=False` hoặc không thấy tài sản (`visible_assets(approver)`).

### W8. Ô tìm cho chọn mục đã ngừng dùng, bấm lưu mới báo lỗi
`apps/accounts/list_definitions.py:11`, `apps/catalogs/list_definitions.py:9`, so với `form_base.py:59-60` và `line_forms.py:21-24`

- **Tình huống:** ô tìm trả mọi nhân viên và đối tác, còn form chỉ nhận mục đang dùng. Người dùng chọn một người đã nghỉ, bấm lưu thì bị báo lựa chọn không hợp lệ. Riêng "Người nhận email" lại nhận người đã nghỉ (`form_base.py:59` chỉ xét ô chọn một).
- DB phát triển chưa có mục ngừng dùng nên chưa gặp; dữ liệu chuyển từ site cũ có thể có.
- **Sửa:** thêm ô tìm riêng cho form, chỉ trả mục đang dùng; giữ ô tìm hiện tại cho bộ lọc danh sách. Lọc `active` cho cả `email_recipients`.

## Suggestion

| # | Vị trí | Vấn đề và tình huống | Đề xuất |
|---|---|---|---|
| S1 | `form_base.py:70-75` | Phiếu đã có người nghiệm thu thì danh sách chọn mất thứ tự: truy vấn dựng lại bỏ `order_by`, mà `User` không có thứ tự mặc định (đã kiểm: `order_by` rỗng) | Áp lại `allowed.query.order_by` |
| S2 | `detail.html:27` | Liên kết tới ô lỗi nằm ở tab đang ẩn: bấm không có tác dụng. Chỉ tab lỗi đầu tiên được mở | Trong `order-form.js`, bấm liên kết thì mở tab chứa ô rồi focus |
| S3 | `views.py:91`, `forms.py:157` | File ảnh ở lại đĩa mãi: khi thay hoặc bỏ ảnh, và khi lưu kèm chuyển trạng thái bị từ chối (transaction huỷ nhưng file đã ghi) | Xoá file cũ bằng `on_commit`; xoá file mới khi transaction huỷ |
| S4 | `chatter/views.py:95-108` | Kiểm khoá tài liệu không giữ khoá phiếu: phiếu đóng đúng lúc đang gửi file thì file vẫn vào. Khoảng hở rất ngắn | Kiểm và tạo trong transaction có khoá phiếu |
| S5 | `task_groups.py:17-22`, `line_views.py:143` | Nhóm công việc đã ngừng dùng bị gỡ khỏi phiếu khi bấm cập nhật. Cũng không bỏ được hết nhóm vì ô bắt buộc | Giữ nhóm đang gắn như `LineForm` |
| S6 | `transitions.py:84`, `base.py` | Thư gửi trong lúc xử lý request, sau commit. Máy chủ thư treo thì mỗi lần kéo thẻ có thể chờ từ 10 giây; production chỉ có 2 × 4 luồng | Chấp nhận khi email còn tắt; trước khi bật thì đưa sang tác vụ nền |
| S7 | `transition_table.py:17-20` | Huỷ phiếu từ trạng thái 7 sẽ vô hiệu dòng dừng máy, nhưng câu hỏi lại không nói | Bổ sung câu đó |
| S8 | `side_lists.py:168`, `lists/views.py:132-154` | Biểu đồ dừng máy vẽ mỗi tài sản một cột, không giới hạn, xếp theo cây chứ không theo số giờ. Nhiều tài sản thì không đọc được | Hiện 20 tài sản dừng lâu nhất; bảng dưới giữ đủ |
| S9 | `detail_context.py:111`, `templatetags/order_form.py:35` | Mã thừa: `confirmed_actions` không nơi nào dùng; `not isinstance(value, datetime)` luôn đúng với `Decimal` | Xoá |
| S10 | `config/settings/base.py`, `compose.yaml` | Chỉ có `EMAIL_USE_TLS`; máy chủ thư dùng cổng 465 (SSL) không cấu hình được | Thêm `EMAIL_USE_SSL` nếu cần |
| S11 | `apps/workorders/models.py` | 362 dòng, vượt mốc 200 của dự án | Tách dòng con và `DowntimeHistory` |

## Đã kiểm và đạt

- **Bảng luật:** 15 hành động và toàn bộ bảng khoá trường khớp `reference-rules.md` mục 2, 3. Test chép bảng độc lập với mã chính.
- **Khoá trường ở máy chủ:** trường khoá bị bỏ khỏi form; lưu kèm chuyển trạng thái nằm trong một transaction, xét khoá theo trạng thái trước khi chuyển. Dòng con và nhóm công việc kiểm lại sau khi giữ khoá.
- **Quyền:** mọi POST đều kiểm quyền và phạm vi Site. Thiếu quyền trả 403, ngoài Site trả 404.
- **Lịch sử dừng máy:** 7→8, 7→4, 7→6, 7→1 đều vô hiệu; 8→4 giữ vô hiệu; đóng lại dùng lại dòng cũ; `close_history` đi cùng đường ghi.
- **Tiến độ:** đóng thì 100; rời 7/8 hoặc mở lại từ 3 thì 0; 7→8 giữ 100.
- **Thứ tự khoá:** chỉ khoá dòng phiếu, bộ đếm lấy sau cùng; không thấy đường nào khoá ngược.
- **Email:** gửi sau commit, tiêu đề đã gộp xuống dòng, lỗi SMTP không ảnh hưởng thao tác.
- **Chèn HTML/JS và CSP:** `innerHTML` ở kanban chỉ nhận thẻ do template đã thoát ký tự; hộp hỏi lại dùng `textContent`; không có script hay style nội tuyến.
- **N+1:** không thấy ở form, kanban và ba danh sách phụ.
- `floor-guard` báo 15 chỗ, đều có lý do: `type: ignore`/`noqa` về kiểu, một `skip` cho kéo chuột trên điện thoại, và phép đếm cột kanban đổi vì nay có thêm cột trống.

## Thay đổi hành vi ở màn hình có sẵn

- **Trang phiếu** (`views.py:53`): trước chỉ đọc; nay là form nhiều tab cho người có quyền sửa.
- **Kanban** (`lists/views.py:113`): trước chỉ hiện cột có phiếu; nay thêm cột trống mà người xem chuyển tới được, thẻ kéo thả được.
- **Người nghiệm thu** ở form và nhập CSV (`form_base.py:32`): trước nhận mọi tài khoản đang hoạt động; nay chỉ người cùng Site hoặc được xem mọi Site, và phải thấy tài sản.
- **Danh mục ngừng dùng** ở form và nhập CSV (`form_base.py:59`): trước nhận; nay từ chối.
- **Lỗi ngày dự kiến** (`form_base.py:86`): trước là lỗi chung của form; nay gắn vào ô ngày kết thúc.
- **Đính kèm file ở phiếu** (`chatter/views.py:95`): nay bị khoá ở 3, 7, 8, 12, 13, 14.
- **Biểu đồ** (`lists/chart.html`): tiêu đề lấy từ `chart_title`; vẽ được tổng tiền, tổng giờ thay cho số dòng.
- **Chip bộ lọc** (`chips.py:29`): ô chọn thường hiện nhãn thay cho mã.
- **Menu:** thêm ba danh sách phụ và Cấu hình chung.

## Khoảng trống kiểm thử

| Phần | Thiếu | Ưu tiên |
|---|---|---|
| `services.lock_work_order`, `transitions.apply` | Hai kết nối thật cùng chuyển một phiếu (W2) | Cao |
| `views.check_version` | Báo cũ khi **trạng thái** đã đổi (W1); test hiện chỉ đổi nội dung | Cao |
| `changes.OrderEdit` | Nhật ký khi đổi tài sản sang Site khác (W3) | Cao |
| `line_views` nhánh `fill` | Dòng đã bị người khác sửa (W6) | Vừa |
| `notifications.recipients` | Người đã nghỉ, người ngoài Site (W7) | Vừa |
| Đính kèm file | Gửi thẳng POST khi phiếu đã khoá tài liệu | Vừa |

## Chấm điểm

| Tiêu chí | Điểm | Căn cứ |
|---|---|---|
| Đúng đắn | 7 | W1, W2, W4, W5, W6 |
| Bảo mật | 8 | Quyền và Site chặt; còn W3, W7 |
| Dễ bảo trì | 9 | Luật khai báo một chỗ, mô-đun nhỏ |
| Hiệu năng | 8,5 | Không N+1; thư gửi trong request (S6) |
| Kiểm thử | 8 | Ma trận đủ; thiếu test đồng thời |
| Phong cách | 9 | Nhất quán; `models.py` dài |
| **Tổng** | **8,1** | **PASS** |

## Để ngoài phạm vi

- Ô tìm nhân viên không lọc theo Site: có từ phase 3, danh mục nhân viên là dữ liệu chung.
- Người chỉ có quyền `wo_*` mà không có quyền sửa vẫn chuyển được trạng thái: đúng theo bảng quyền.
- Kanban so cột nguồn trước khi giữ khoá: `apply` vẫn kiểm lại trạng thái, rủi ro nhỏ.
- Nút gửi email ẩn khi tiến độ 100% nhưng máy chủ không chặn: không có quy tắc nào cấm.
- 2.498 phiếu mẫu gắn dự án của Site khác: đã ghi trong `adr-001-checkpoint.md`.

## File bỏ qua (35)

- 22 ảnh `reports/ui-verify/*.png`: không mở, nên **chưa đánh giá giao diện bằng mắt**.
- `sortable.min.js` (đã nén, chỉ tìm chuỗi nguy hiểm), `sortablejs/LICENSE`, `icons.svg` (sinh tự động).
- 10 file trạng thái và báo cáo do công cụ sinh: `project-context-snapshot.md`, `bootstrap-report.json`, `readiness-report.json`, `readiness-report.md`, `events.ndjson`, `item-status.json`, `phase-registry.json`, `work-items.yaml`, `workflow-status.yaml`, `commit-latest.md`.

## Câu hỏi còn mở

1. W5: Lịch sử dừng máy là bản chụp lúc đóng, hay phải theo phiếu khi nguyên nhân được sửa sau đó?
2. W4: nút gửi email nên tự lưu phiếu, hay bắt lưu trước?

Chưa chạy `mark-evidence.cjs`: lệnh này ghi vào thư mục kế hoạch, trái yêu cầu chỉ được ghi báo cáo.
