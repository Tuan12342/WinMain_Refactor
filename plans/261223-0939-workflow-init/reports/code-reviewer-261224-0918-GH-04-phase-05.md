# Review phase 5: Màn hình tài sản

Ngày 2026-12-24. Chỉ đọc: không chạy pytest, không sửa mã, không ghi DB.

**Điểm: 7,8/10. Trên ngưỡng 7,0 nhưng chưa nên commit: 0 Critical, 9 Warning, 10 Suggestion.** Sửa W1 đến W4 trước. Agent tester đang giữ 7 test đỏ, ứng với W1, W2, W6 (2 test), W8, W9 và S1.

## Phạm vi

- So với `HEAD` (b01ad5c), gồm file chưa theo dõi. 132 đường dẫn = 119 đã đọc + 13 bỏ qua (danh sách ở cuối). Trong đó có 5 file test và 1 báo cáo tester thêm vào trong lúc review.
- Nhãn kiểm chứng: **[Đã chạy]** tôi chạy thử; **[Tester]** có test đỏ trong `tester-261224-0918-GH-04-phase-05.md`; **[Suy luận]** đọc mã.

## Critical

Không có.

## Warning

### W1. Chuyển tài sản sang Site khác thì phiếu mang theo tên dự án, tên tài sản của Site cũ
`apps/assets/relocation.py:58-71`; hiện ra ở `apps/workorders/list_definitions.py:125`, trang phiếu và nhật ký phiếu (`apps/workorders/changes.py:42-43`)

- **Tình huống 1 [Tester]:** phiếu trên máy ở Site A có dự án của Site A. Chuyển máy sang Site B. Người B mở phiếu là thấy tên dự án. Danh sách, nhóm theo dự án và Excel dùng cùng dữ liệu [Suy luận].
- **Tình huống 2 [Suy luận]:** phiếu nháp ở Site A từng đổi tài sản từ máy 1 sang máy 2, nhật ký ghi đường dẫn đầy đủ của cả hai. Chuyển máy 2 sang Site B thì người B đọc được các đường dẫn đó. Phần che ở `changes.py:57` chỉ chạy khi đổi tài sản trên phiếu, không chạy khi tài sản đổi Site.
- Trái quy tắc ghi ở `services.check_project` và chú thích ở `relocation.py:65`.
- **Sửa:** trong `relocate`, khi nhánh ra khỏi một Site, với các phiếu của cả nhánh: gỡ dự án không còn hợp lệ theo `check_project` (ghi nhật ký không kèm tên), và che giá trị `asset`, `project` trong `ChangeLog` cũ. Cần chốt gỡ hẳn hay chỉ ẩn lúc hiện (câu hỏi 1).

### W2. Lịch sử đổi vị trí lộ đường dẫn Site cũ khi chính vị trí đó cũng chuyển Site
`apps/assets/record_models.py:155-161`, `:231-238`

- **Tình huống [Tester]:** máy rời "Site A / Kho" sang Site B, sau đó Kho cũng sang B. Người B thấy "Site A / Kho" ở tab Lịch sử. Danh sách và Excel dùng cùng nhãn.
- **Dễ gặp hơn, qua `to_name` [Suy luận]:** chuyển máy vào Kho khi cả hai còn ở A, rồi chuyển cả Kho (kèm máy) sang B. Chỉ cần một lần đổi Site.
- **Nguyên nhân:** quyền xem xét theo chỗ đứng **hiện tại** của vị trí, còn chữ hiện ra là tên đầy đủ **lúc chuyển**.
- **Sửa:** với người không xem mọi Site, hiện `from_asset.full_name`, `to_asset.full_name` hiện tại (thêm vào `select_related`) thay cho tên đã lưu.

### W3. Lưu lại sau báo "người khác vừa sửa" sẽ đè mất ô mà mình không hề sửa
`apps/assets/asset_views.py:95-101`, `:124-131`

- **Tình huống [Đã chạy phần form]:** A mở trang. B sửa Serial và lưu. A chỉ sửa Ghi chú rồi lưu, bị báo cũ. Trang hiện lại Serial **cũ** kèm `version` mới. A bấm Lưu lần nữa thì Serial của B mất. Kết quả chạy: `changed_data = ['serial', 'note']`.
- Câu báo gọi Serial là "dữ liệu bạn đang nhập" và không cho biết giá trị B vừa lưu, nên A khó nhận ra.
- **Nặng nhất:** B vừa đổi vị trí kèm mã mới. A lưu lại thì "Vị trí chi tiết" quay về mã cũ, lệch với `LocationHistory`.
- **Sửa:** gửi kèm giá trị ban đầu của từng ô (`show_hidden_initial` hoặc một ô JSON). Ô A không đổi thì lấy giá trị đang lưu; chỉ báo xung đột ở ô cả hai cùng đổi, kèm giá trị hiện tại.
- Kèm theo: `show()` đọc `version` sau khi transaction đã xong. Có người lưu đúng lúc đó thì A nhận phiên bản chưa từng được so. Nên dùng `version` đã đọc khi giữ khoá.
- Form phiếu dùng cùng cách này (`workorders/views.py:137-157`), nên sửa chung.

### W4. Tab Vật tư bị lồng vào chính nó sau mỗi thao tác trên dòng
`apps/assets/tab_views.py:104-108`; `templates/core/lines/table.html:25,28,41`; `templates/core/lines/form.html:1`; `templates/assets/tab_parts.html:1`

- **Tình huống:** bấm "Thêm vật tư". Nút thay `#lines-parts`, nhưng máy chủ trả cả khối `#parts-block` (ô chọn BOM và bảng). Khối mới nằm trong khối cũ, nên có hai ô chọn BOM và hai nút "Cập nhật vật tư từ BOM". Sửa, xoá, lưu, huỷ tiếp thì mỗi lần thêm một lớp, id bị trùng.
- **Con trỏ cũng bị lạc:** `line-focus.js` chỉ xét phần tử gốc vừa thay; `#parts-block` không có `data-focus`. Bấm "Cập nhật vật tư từ BOM" cũng gặp.
- **[Đã chạy]** dựng `tab_parts.html`: gốc là `#parts-block`, nút Thêm có `hx-target="#lines-parts"`, dự án không dùng `hx-select`. Chưa mở trình duyệt. e2e chỉ bấm nút BOM nên không bắt được.
- **Sửa:** bỏ phần ghi đè `show` ở `AssetLineOwnerView` để thao tác dòng chỉ trả `core/lines/table.html`; giữ `tab_parts.html` cho `AssetBomView`. `line-focus.js` tìm thêm `[data-focus]` bên trong. Thêm e2e: thêm rồi sửa một dòng, đếm còn đúng một `#parts-block`.

### W5. Đổi vị trí làm mất các ô chưa lưu trên form tài sản
`apps/assets/asset_views.py:151-153`; `templates/assets/detail.html:26`

- **Tình huống [Suy luận]:** sửa Serial, Ghi chú, chưa lưu mà bấm "Đổi vị trí" và xác nhận. Trang tải lại, các ô vừa sửa mất, chỉ có thông báo thành công. Cùng loại với W4 của phase 4.
- **Sửa:** khi form chính có thay đổi thì chặn nút và ghi "Lưu tài sản trước khi đổi vị trí", hoặc hỏi lại trước khi mở hộp thoại.

### W6. Xoá tài sản cùng lúc với người khác đang ghi thì có người nhận lỗi 500
`apps/assets/services.py:174-190`; `apps/workorders/services.py:41-58`

- **Tình huống 1 [Tester]:** A đang tải ảnh, B xoá tài sản. B không thấy ảnh chưa ghi xong, rồi vỡ khoá ngoại (`IntegrityError`, không phải `ProtectedError`). Vật tư, đối tác, sự kiện đi cùng đường khoá [Suy luận].
- **Tình huống 2 [Tester]:** A đang tạo phiếu, B xoá xong. A nhận lỗi khoá ngoại lúc ghi.
- Dữ liệu không hỏng; khoảng hở hẹp.
- **Sửa:** `delete_asset` giữ khoá dòng tài sản ngay sau khoá cây, trước khi kiểm và gom file. `create_work_order` giữ khoá tài sản rồi đọc lại; không còn thì ném `ValidationError`.

### W7. Một ảnh nhỏ có thể ngốn khoảng 600 MB bộ nhớ
`apps/assets/images.py:26`, `:42-57`

- **[Đã chạy]** ảnh PNG 40 triệu điểm, file chỉ 161 KB: tiến trình lên tới 698 MB, mất 2,6 giây. JPEG cùng cỡ: 547 MB. Số này gồm cả phần Django đã nạp.
- **Tình huống:** container web trên máy phát triển giới hạn 768 MB; production có 2 tiến trình × 4 luồng và không đặt giới hạn. Hai người tải ảnh lớn cùng lúc là có thể hết bộ nhớ, web bị dừng.
- **Nguyên nhân:** cùng lúc giữ ảnh gốc, bản xoay, bản đổi kiểu và bản chép để thu nhỏ.
- **Sửa:** thu ảnh về cạnh dài khoảng 2.560 px ngay sau khi mở (JPEG gọi `draft()` trước), tạo ảnh nhỏ từ bản đã thu, hạ `MAX_PIXELS` và cho xử lý từng ảnh một trong mỗi tiến trình.

### W8. Ảnh JPEG hỏng phần EXIF gây lỗi 500
`apps/assets/images.py:48`, `:58`

- **[Tester]** `exif_transpose` ném `struct.error`, không nằm trong các lỗi được bắt. Người dùng thấy "Kiểm tra mạng rồi bấm lại", nên cứ thử lại mãi.
- **Sửa:** bắt thêm `struct.error`. Tốt hơn: đọc hướng xoay lỗi thì bỏ qua bước xoay và vẫn nhận ảnh.

### W9. Người không được xem phiếu vẫn thấy tổng chi phí của phiếu
`apps/assets/asset_lists.py:31`, `:98`

- **[Tester]** tab Lịch sử giấu chi phí khi thiếu `workorders.view_workorder`, nhưng bốn danh sách tài sản vẫn hiện cột "Tổng chi phí". Excel dùng cùng bộ cột. Vai trò gặp: Tài sản / Khách, Nhân viên, Quản lý.
- Site cũ hiện cột này cho mọi người, đặc tả không nói rõ, nên cần chốt (câu hỏi 2).
- **Sửa nếu cần giấu:** cho `Column` khai báo quyền cần có, áp cho cả bảng và Excel.

## Suggestion

| # | Vị trí | Vấn đề | Đề xuất |
|---|---|---|---|
| S1 | `images.py:84-90` | DB từ chối dòng ảnh thì hai file còn trên đĩa, vì `saved` gán sau `save()` **[Tester]**. View đã chặn ô sai nên khó gặp | Lấy tên file trong `except`, từ `image` |
| S2 | `asset.js:7` | `querySelector("[role=alert], h2")` luôn trả `h2` vì nó đứng trước trong trang. Lưu lỗi thì con trỏ không tới thông báo | Tìm `[role=alert]` trước, không có mới lấy `h2` |
| S3 | `record_models.py:160`, `:234` | Vị trí cũ đã xoá: người của chính Site đó thấy "(ngoài Site của bạn)", trái chú thích ở dòng 178 | Phân biệt "đã xoá" với "ngoài Site"; gộp khi sửa W2 |
| S4 | `gallery.html`, `tab_employees.html`, `tree_nodes.html:21` | Tải hoặc bỏ ảnh, lưu người dùng, bấm "Xem thêm" xong thì con trỏ về đầu trang | Gắn `data-focus` như bảng dòng con |
| S5 | `asset_forms.py:115` | "Vị trí chi tiết" sửa được ngay trên form nên không vào lịch sử đổi vị trí | Chốt ý định (câu hỏi 3) |
| S6 | `action_forms.py:34` | Ngày đổi vị trí nhận cả ngày tương lai; dòng đó sẽ đứng đầu lịch sử | Chặn ngày sau hiện tại |
| S7 | `tab_views.py:158-162`, `:137-141` | Hai người cùng lưu danh sách người dùng hoặc BOM: người sau đè người trước, không báo | Gửi kèm danh sách ban đầu, chỉ áp phần thêm và bớt |
| S8 | `tab_views.py:178` | File ảnh mất trên đĩa thì 500 | Trả 404 |
| S9 | `models.py:199`, danh mục BOM | Xoá BOM đang gán cho tài sản thì gỡ âm thầm | Chặn xoá, gợi ý bỏ "đang dùng" |
| S10 | `asset_views.py:51` | Có quyền thêm mà thiếu quyền xem thì tạo xong gặp 403. Vai trò hiện tại không gặp | Đòi cả hai quyền như `AssetView` |

## Đối chiếu yêu cầu

| Mục | Kết quả |
|---|---|
| 6 mục menu, lọc theo lớp | Đạt |
| FR-013 `năm.tháng` | Đạt, có test năm nhuận và ngày tương lai |
| FR-014 cha chỉ nhập lúc tạo; `relocate` khoá cây, đọc lại, chặn con cháu và ngoài Site | Đạt. Hộp thoại có nêu số tài sản và việc phiếu đi theo |
| Bước 1, 2: danh sách, cây nạp dần, tìm phẳng kèm đường dẫn | Đạt |
| Bước 3: 9 tab, nạp khi mở | Đạt một phần: tab Vật tư lỗi (W4). Bốn tab có ô nhập tải sẵn để lưu một lần, hợp lý. "Tài sản con" (FR-015) là liên kết tới danh sách, không phải tab |
| Bước 4: 4 ảnh, 5 MB, ảnh nhỏ, xoá metadata | Đạt; còn W7, W8 |
| Bước 5: cập nhật từ BOM | Đạt ở dịch vụ |
| Bước 6: tab Lịch sử | Đạt; còn W2 |
| Bước 7: Đổi vị trí | Đạt một phần: W1, W5 |
| Bước 8: sự kiện | Đạt, quyền riêng đúng bảng quyền |
| Bước 9: chặn xoá, gợi ý "Ngừng sử dụng" | Đạt; còn W6 |
| Nối từ phase 2, 3 (`update_asset`, `back_url`, trao đổi) | Đạt |
| Test cách ly Site | **Chưa đạt**: 2 test đỏ (W1, W2) |
| Mở cây và form dưới 1 giây | Đạt theo `test_speed.py` của tester. Tôi đo riêng cây và danh sách, xem dưới |

## Đã kiểm và đạt

- **Quyền hai lớp:** mọi view tài sản kiểm quyền Django rồi tìm trong `visible_assets`. Bộ lọc, ô tìm, `?parent=` và ảnh đều theo phạm vi.
- **Toàn vẹn cây:** ghi cây luôn khoá trước, đọc lại sau; `update_asset` chỉ ghi `update_fields`. Không thấy đường nào khoá ngược.
- **Tốc độ [Đã chạy, 3.600 tài sản]:** gốc cây 0,28 giây; tìm trong cây 0,09; danh sách 0,38; Excel 1,7. Số truy vấn 1 đến 13, không thấy N+1. Form và tab Lịch sử tôi chưa đo vì DB phát triển chưa chạy migration mới.
- **Phần tách dùng chung:** dòng con của phiếu giữ nguyên thứ tự khoá, kiểm trạng thái, so phiên bản. Ngày không giờ lọc và nhóm đúng. `other_views`, `base` không ảnh hưởng danh sách cũ.
- **Migration:** chỉ thêm bảng, không khoá bảng lớn. Ràng buộc ô ảnh có ở DB.
- **CSP:** không có script, style nội tuyến.
- ruff check, ruff format, mypy trên `apps/`: sạch.
- `floor-guard` báo 6 chỗ, đều có lý do: chú thích kiểu, import để đăng ký, hai hàm trừu tượng, một `except` trong test dò lỗi.

## Thay đổi hành vi ở màn hình có sẵn

- **Nhập CSV tài sản** (`asset_forms.py:31-70`): trước nhận danh mục ngừng dùng và ngày bảo hành ngược; nay từ chối. Thêm cột Ngày sản xuất. Nút quay lại về danh sách tài sản.
- **Câu hỏi xoá dòng của phiếu** (`core/lines/table.html:28`): bỏ chữ "khỏi phiếu".
- **Dòng con trên điện thoại** (`order-form.css:269`): cột số căn trái, áp cả cho phiếu.
- **Tên trang tính Excel** (`export.py:27`): ký tự bị cấm đổi thành `-`; trước đây tiêu đề có `/` sẽ lỗi.
- **Menu:** thêm nhóm Tài sản.

## Khoảng trống kiểm thử

| Phần | Thiếu | Ưu tiên |
|---|---|---|
| `tab_parts.html` | Thêm, sửa, xoá dòng trong trình duyệt (W4) | Cao |
| `AssetDetailView.post` | Bấm Lưu lần hai sau báo cũ (W3); test hiện dừng ở lần đầu | Cao |
| `relocate` | Nhật ký phiếu sau khi đổi Site (W1); `to_name` (W2) | Cao |
| `asset.js` | Con trỏ khi hộp thoại báo lỗi; form chưa lưu (S2, W5) | Vừa |
| `core/lines/views.py` | Nhánh 404, 403, dòng đã xoá (phủ 82%) | Vừa |

## Chấm điểm

| Tiêu chí | Điểm | Căn cứ |
|---|---|---|
| Đúng đắn | 7 | W3, W4, W5, W6 |
| Bảo mật | 7 | Quyền chặt, nhưng W1, W2 lộ tên Site cũ |
| Dễ bảo trì | 9 | Khung dòng con tách gọn, mô-đun nhỏ |
| Hiệu năng | 8 | Truy vấn tốt; W7 |
| Kiểm thử | 8,5 | Phủ 97%, có test hai kết nối; thiếu W3, W4 |
| Phong cách | 9 | Nhất quán |
| **Tổng** | **7,8** | **Đạt ngưỡng; sửa W1 đến W4 rồi mới commit** |

## Để ngoài phạm vi

- `full_name` của gốc Site có tên các cấp phía trên: có từ phase 2, test cây coi là chủ ý.
- Bình luận, lý do đổi vị trí do người dùng tự gõ có thể nhắc tên Site cũ: không che tự động được.
- Nhân viên và mã vị trí không lọc theo Site: danh mục dùng chung.
- CVE của Pillow: đã biết.

## Ghi chú vận hành

Container `winmain-cmms-web-1` đang lỗi `No module named 'PIL'` vì chạy image cũ. Image `winmain-cmms:dev` mới đã có Pillow, cần tạo lại container web và scheduler. DB phát triển chưa chạy `catalogs.0003`, `assets.0005`; container web tự chạy khi khởi động.

## File bỏ qua (13)

- `static/img/icons.svg`, `uv.lock`: sinh tự động.
- 11 file trạng thái và báo cáo do công cụ sinh: `project-context-snapshot.md`, `plan-status.yaml`, `bootstrap-report.json`, `readiness-report.json`, `readiness-report.md`, `events.ndjson`, `item-status.json`, `phase-registry.json`, `work-items.yaml`, `workflow-status.yaml`, `commit-latest.md`.

Chưa mở ảnh chụp màn hình hay trình duyệt, nên **chưa đánh giá giao diện 375px bằng mắt**.

## Câu hỏi còn mở

1. W1: tài sản sang Site khác thì gỡ dự án khỏi phiếu, hay giữ và ẩn với người ngoài Site cũ?
2. W9: người không có quyền xem phiếu có được xem tổng chi phí của tài sản không?
3. S5: đổi "Vị trí chi tiết" trên form có cần ghi vào lịch sử đổi vị trí không?

Chưa chạy `mark-evidence.cjs`: lệnh này ghi vào thư mục kế hoạch, trái yêu cầu chỉ được ghi báo cáo.

---

# Soát lại sau khi sửa (2026-12-24)

Chỉ soát phần vừa sửa cho W1 đến W9, S1 đến S4, S6, S8 đến S10 và các nơi gọi trực tiếp. **0 Critical, 2 Warning mới, 4 Suggestion mới. Điểm 8,5/10.** Cả hai Warning do bản sửa W1 và W6, và cùng một cách sửa.

## Warning

### W10. Nhập CSV phiếu và tạo phiếu cùng lúc có thể khoá chéo nhau (deadlock)

`apps/workorders/services.py:67`, `:81`; `apps/core/imports/views.py:67-70`. **Suy luận** từ thứ tự khoá, chưa dựng hai phiên.

Bản sửa W6 cho `create_work_order` khoá dòng tài sản rồi mới khoá bộ đếm số phiếu. Nhập CSV tạo tới 1.000 phiếu trong một transaction, nên từ dòng thứ hai trở đi thứ tự bị đảo: đang giữ bộ đếm rồi mới xin khoá tài sản.

1. A nhập CSV, đã ghi dòng 1 (tài sản X), đang giữ bộ đếm.
2. B tạo phiếu cho tài sản Y: khoá được Y, chờ bộ đếm của A.
3. A tới dòng của Y: chờ B. PostgreSQL huỷ một bên. `save_row` chỉ bắt `ValidationError` và `IntegrityError`, nên bên bị huỷ nhận lỗi 500; nếu là A thì mất cả lần nhập.

Hai người cùng nhập CSV, hoặc nhập CSV cùng lúc với đổi vị trí một nhánh, cũng gặp. Trước bản sửa không có lỗi này.

### W11. Phiếu đang ghi dở lúc đổi vị trí vẫn mang tên dự án của Site cũ

`apps/workorders/services.py:48-53`, `apps/assets/relocation.py:61`, `apps/workorders/form_base.py:85-86`, `apps/workorders/views.py:91`. **Suy luận** từ thứ tự khoá, chưa dựng hai phiên.

`release_projects` tìm phiếu trước khi `relocate` chạm vào dòng tài sản, và chỉ thấy phiếu đã ghi xong:

- **Tạo phiếu:** A tạo phiếu có dự án P, chưa ghi xong. B đổi vị trí: không thấy phiếu đó, rồi mới chờ A ở bước ghi cây. A ghi xong, B chuyển tiếp. Phiếu sang Site mới mà vẫn gắn P. Khoá ở `services.py:67` không chặn được.
- **Sửa phiếu:** phiếu chưa có dự án không nằm trong câu tìm nên không bị khoá. A gắn P (kiểm theo vị trí cũ) trong lúc B chuyển tài sản, kết quả như trên. Đổi phiếu sang một tài sản trong nhánh cũng vậy.

Khung thời gian hẹp, nhưng hậu quả là lộ tên dự án sang Site khác (FR-001) và không tự hết.

Chiều ngược lại: dòng 53 đọc lại theo `pk` mà không kiểm lại điều kiện. Trong lúc chờ khoá, nếu phiếu vừa được chuyển sang tài sản ngoài nhánh thì dự án đúng của nó bị gỡ nhầm; nếu dự án vừa được bỏ thì nhật ký có thêm một dòng sai.

### Cách sửa chung cho W10 và W11

1. Gọi `lock_asset_tree()` ở đầu `create_work_order`, trước khi đọc tài sản. Lần nhập CSV giữ khoá cây từ dòng đầu, nên tạo, xoá, đổi vị trí xếp hàng và không còn khoá chéo.
2. Gọi `lock_asset_tree()` trước `lock_work_order` trong `WorkOrderDetailView.post`. Thứ tự cây → phiếu trùng với `relocate`. Không gọi sau khi đã giữ phiếu, vì sẽ ngược thứ tự.
3. Ở `services.py:53`, lọc lại `asset__path__startswith=branch.path, project__isnull=False`.
4. Thêm test hai kết nối: tạo phiếu có dự án chồng với đổi vị trí; nhập hai dòng chồng với tạo phiếu. `tests/assets/races.py` đã có sẵn khung, hiện chưa có ca nào cho đổi vị trí và phiếu.

Đổi lại: trong lúc nhập CSV phiếu, việc sửa cây tài sản và lưu phiếu phải chờ. Nhập CSV tài sản hiện đã như vậy.

## Suggestion

- **S11.** `apps/workorders/views.py:94`, `apps/core/stale.py:39`. Người vừa bị thu quyền sửa phiếu mà bấm Lưu trên trang cũ, khi phiếu cũng vừa đổi, thì `make_form` trả `None` và `merge_stale` ném `AttributeError`: lỗi 500 thay vì 403. **Đã chạy** `merge_stale(data, None)`; đường đi qua view là suy luận. Sửa: chỉ ghép khi có form.
- **S12.** `apps/assets/images.py:62`. Ghi chú "khoảng 200 MB" chỉ đúng với PNG RGB và JPEG. **Đã chạy** với ảnh 25 triệu điểm, phần tăng thêm: WebP 455 MB, PNG 16 bit 312 MB, PNG bảng màu 289 MB, PNG RGBA 264 MB. Khoá chỉ có tác dụng trong một tiến trình; gunicorn chạy 2 worker nên có thể cần khoảng 0,9 GB cùng lúc. Sửa ghi chú, tính số này khi đặt RAM cho máy chủ, hoặc hạ mức điểm ảnh cho WebP.
- **S13.** `apps/core/chatter/panel.py:71-72`. `redact` chạy theo từng nhóm nhật ký. **Đã chạy:** 10 nhóm có đổi tài sản hoặc dự án tốn 40 truy vấn. Gọi một lần cho cả danh sách trước khi nhóm.
- **S14.** `apps/workorders/services.py:67-70`. Sau khi chờ khoá, hàm không kiểm lại tài sản còn trong phạm vi của `by`. Tài sản vừa sang Site khác thì phiếu vẫn được tạo ở đó và người tạo không thấy. **Suy luận.** Dùng `reread_asset(asset, by)` khi có `by`.

## Thứ tự khoá

Với `relocate`, `release_projects`, `lock_work_order`, `delete_asset`, `lock_asset`, **không thấy khoá chéo** (suy luận):

- `relocate`: cây → phiếu theo `pk` → dòng tài sản. Sau khi giữ tài sản, nó không chờ phiếu nào nữa.
- Sửa phiếu: phiếu → tài sản (khoá ngoại, lúc commit). Cùng chiều với `relocate`.
- `delete_asset`: cây → tài sản. `lock_asset`: một tài sản, không xin khoá cây hay phiếu sau đó.
- Chỉ `create_work_order` gọi nhiều lần trong một transaction là phá thứ tự (W10).

## Trạng thái từng mục

| Mục | Kết quả |
|---|---|
| W1 | Đóng trong trường hợp thường; còn khe tranh chấp W11. Nhật ký cũ được che đúng |
| W2, S3 | Đóng. Người theo Site chỉ đọc tên hiện tại của vị trí họ thấy; vị trí đã xoá có nhãn riêng |
| W3 | Đóng. Ô không sửa lấy dữ liệu mới, ô cả hai cùng sửa được nêu tên. Còn S11 |
| W4 | Đóng. Mọi thao tác đều thay đúng `#lines-parts` |
| W5, S2 | Đóng |
| W6 | Đóng cho việc xoá; bản sửa sinh ra W10 |
| W7 | Giảm từ 698 MB xuống cao nhất 511 MB cho cả tiến trình; còn S12 |
| W8, S1 | Đóng (đọc mã). Hướng chụp vẫn đúng và EXIF bị bỏ ở JPEG, PNG, WebP (đã chạy) |
| W9 | Đóng ở bảng, nhóm, Excel, sắp xếp; dòng gọn cho màn hình hẹp không hiện chi phí |
| S4, S6, S8, S9, S10 | Đóng (đọc mã) |
| S5, S7 | Chờ chủ dự án; để nguyên |
| `attributesToSettle` | Không thấy hỏng gì: `line-focus.js` và `asset.js` dựa vào sự kiện `htmx:afterSettle`, không dựa vào thuộc tính (đọc mã) |

## Đã chạy

- `ruff check`, `ruff format --check`, `mypy apps`: sạch.
- Xử lý ảnh ở 10 loại file, `merge_stale`, đếm truy vấn che nhật ký: trong container tạm, chỉ đọc.
- Câu truy vấn danh sách đổi vị trí với 3 người theo Site chạy không lỗi, nhưng DB phát triển chưa có dòng nào nên không kiểm được nội dung.
- Không chạy pytest và e2e theo yêu cầu; kết quả của hai bộ này là do điều phối báo. Chưa thử trên trình duyệt.

## Chấm điểm lại

| Tiêu chí | Trước | Nay | Căn cứ |
|---|---|---|---|
| Đúng đắn | 7 | 8 | W3 đến W6 đã sửa; W10 mới |
| Bảo mật | 7 | 8,5 | W1, W2, W9 đã sửa; còn khe hẹp W11 |
| Dễ bảo trì | 9 | 9 | `stale.py`, `redaction.py` nhỏ, tách rõ |
| Hiệu năng | 8 | 8,5 | Bộ nhớ ảnh giảm; S12, S13 |
| Kiểm thử | 8,5 | 8,5 | Thêm test cho các lỗi cũ; thiếu ca chồng giữa phiếu và đổi vị trí |
| Phong cách | 9 | 9 | Nhất quán |
| **Tổng** | **7,8** | **8,5** | **Đạt ngưỡng; nên sửa W10, W11 trước khi commit** |

`mark-evidence.cjs` vẫn chưa chạy, lý do như trên.
