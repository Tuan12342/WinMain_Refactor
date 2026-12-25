# Review lần 2: phase 11, nhập dữ liệu site cũ (2026-12-25)

**Điểm 8,3/10. ĐẠT (ngưỡng 7,0). 0 nghiêm trọng, 0 cao, 4 trung bình, 9 thấp.**

Nạp một lần vào DB trống thì không thấy lỗi làm mất dữ liệu. Trước khi mở cho người dùng nên xử lý M1 và M2. M3 và M4 chỉ xảy ra khi nạp lại vào DB đã có dữ liệu.

Nhãn: **[Đã chạy]** tái hiện bằng test tạm với dữ liệu giả; **[Đã đọc]** suy thẳng từ mã; **[Nghi ngờ]** còn phụ thuộc dữ liệu hoặc hành vi chưa kiểm được.

## Phạm vi
- So cây làm việc với `9686e9e`, gồm file chưa theo dõi; bỏ `plans/` và `compose.override.yaml`.
- 67 file đổi = 67 đã đọc + 0 bỏ qua.
- Đã chạy: 12 test tạm (đã xoá) và 34 test có sẵn (`test_shared_projects`, `test_exporter`, `test_guards`, `test_retired_assets`), đều qua; `ruff check` sạch ở các app liên quan.
- Không chạy: cả bộ test, mypy, lệnh xuất thật. Không mở `export/`, không nối site cũ, không chạm DB thật.

## Trung bình

### M1. Dự án có ghi tên Site nhưng không khớp thì mở cho mọi Site [Đã chạy]
`apps/legacy/record_rules.py:131-137`, `apps/assets/models.py:292-297`
- Tên Site không tra được thì dự án vào Site hệ thống, tức thành dự án dùng chung. Trường hợp này gồm: Site mà tài khoản xuất không đọc được, Site đã đổi tên, hai Site trùng tên.
- Tình huống: dự án ghi "Site An", Site này không có trong file xuất. Sau khi nạp, người chỉ thuộc một Site khác vẫn thấy và chọn được dự án đó.
- Danh sách cần xem ghi "Dự án không ghi tên Site", sai với trường hợp này, nên người soát dễ bỏ qua.
- Quy tắc 23 nói về dự án thuộc Site hệ thống, chưa nói về dự án không rõ Site.
- Sửa: chỉ coi là dùng chung khi ô Site trống hoặc đúng là Site hệ thống. Có tên mà không khớp thì ghi loại lỗi riêng kèm tên gốc. Cần người dùng chốt đặt các dự án này ở đâu, ví dụ một Site chưa có tài sản gốc để chỉ quản trị thấy.

### M2. Phiếu nạp vào giữ dự án của Site khác mà không báo [Đã chạy]
`apps/legacy/tables_order.py:75`, `apps/legacy/tables_plan.py:25`
- `check_project` chặn việc này trên web vì lộ tên dự án, nhưng lệnh nạp không kiểm và không ghi vào danh sách cần xem.
- Tình huống: phiếu của tài sản thuộc Site A trỏ tới dự án của Site B. Nạp và đối chiếu đều khớp, phiếu ở Site A vẫn mang dự án của Site B.
- Số phiếu thật bị như vậy: chưa biết.
- Sửa: sau khi nạp Site và tài sản, dùng `check_project` để đếm và liệt kê các phiếu, kế hoạch, luật này; người dùng quyết giữ hay bỏ.

### M3. Lượt xuất mới thiếu bản ghi thì bản ghi cũ vẫn sống, đối chiếu vẫn khớp [Đã chạy]
`apps/legacy/guards.py:26-33,85-97`, `apps/legacy/reconcile.py:53-63`, `apps/legacy/files.py:71,84,137`
- Kiểm tra bản ghi thiếu chỉ xét 6 bảng chính, không xét luật, dòng con, vật tư, Site, người dùng.
- Tình huống 1: luật thời gian bị xoá trên site cũ giữa hai lần xuất. Nạp lại: luật vẫn bật, chạy thử báo 1 phiếu sắp sinh, đối chiếu báo 190/190 khớp. Luật thường được dùng một lần rồi xoá, nên việc này dễ gặp.
- Tình huống 2: dòng công việc của phiếu bị xoá trên site cũ vẫn còn ở web mới.
- Tình huống 3: ảnh tài sản được thay trên site cũ. Web mới giữ ảnh cũ, đối chiếu vẫn báo khớp vì chỉ so ô ảnh.
- Sửa: xét mọi bảng trong `TABLES`, và báo dòng thừa khi đối chiếu. Ảnh thì so nội dung, hoặc từ chối nạp lại khi file khác.

### M4. Nạp lại vẫn ghi đè việc của người dùng ở những chỗ không có nhật ký [Đã chạy]
`apps/legacy/guards.py:64-82`, `apps/legacy/people.py:25-37,58-61`, `apps/legacy/loader.py:90-105`, `apps/legacy/messages.py:153-159`
- Chú thích nói "mọi thao tác trên web đều để lại" dấu vết. Điều này không đúng với ba việc sau:
  - Quản trị khoá tài khoản, bỏ vai trò, đổi người của Site: nạp lại **mở khoá tài khoản, trả lại vai trò cũ** và trả lại danh sách người của Site.
  - Xoá phiếu bằng `delete_work_order`: nhật ký bị xoá theo, nạp lại thì phiếu trở về.
  - Người dùng tự theo dõi phiếu: dòng theo dõi bị xoá.
- Tình huống: đã phân quyền xong nhưng chưa ai sửa phiếu; có người chạy lại lệnh nạp. Lệnh không từ chối và không cảnh báo.
- `docs/deployment-guide.md` mục 8 hứa lệnh sẽ từ chối, nên cũng cần sửa.
- Sửa: DB đã có dữ liệu cũ thì từ chối, trừ khi có `--overwrite`. Cách này xử lý luôn M3.

## Thấp
- **L1 [Đã chạy phần tên, đã đọc phần ghi]** `scripts/legacy_export/__main__.py:36`: `--name ..` cho `Path("..").name == ".."`, nên file ghi ra gốc kho. `hr.employee.jsonl`, `manifest.json` ở đó không bị `.gitignore` chặn, trong khi kho là công khai. Từ chối tên `.` và `..`.
- **L2 [Đã chạy]** `scripts/legacy_export/rpc.py:129-133`: cắt đúng giữa một emoji ở mốc 2 triệu ký tự thì ghép ra ký tự hỏng, ghi file báo `UnicodeEncodeError`. Chạy lại vẫn dừng ở đó. Rất hiếm. Ghép lại qua UTF-16 với `surrogatepass`, và so độ dài với `size`.
- **L3 [Đã chạy một phần]** `rpc.py:74-95,111-115`: trình duyệt trả rỗng (`JSONDecodeError`) hoặc quá giờ (`TimeoutExpired`) thì không được hỏi lại như lỗi khác, và văng traceback. Không mất dữ liệu, chạy lại được.
- **L4 [Đã đọc]** `apps/legacy/files.py:58-60`: một lần xoá file lỗi thì các file sau không được xoá, và lỗi gốc bị che. Tiến trình bị kill thì file đã ghi cũng còn lại. Bọc từng lần xoá và ghi log tên file.
- **L5 [Đã chạy]** `apps/legacy/record_rules.py:35-51`: phiếu đã mở lại vẫn nạp dòng dừng máy là còn hiệu lực, trái KB-02. Khảo sát đếm được 0 dòng thật nên ảnh hưởng nhỏ.
- **L6 [Đã chạy]** `record_rules.py:154-156`: thông số có giá trị nhưng thiếu ngày đọc thì giá trị bị bỏ, không ghi vào danh sách cần xem. Chỉ nên im lặng khi giá trị là 0.
- **L7 [Đã đọc]** `scripts/legacy_export/tables.py:170-177`: `CHECK_UNMAPPED` vẫn thiếu ba bảng luật, phần còn sót của H3 lần trước.
- **L8 [Đã đọc]** `apps/legacy/management/commands/import_legacy.py:21-24`: chỉ so số file, nên file bị cắt cụt khi chép không bị phát hiện, trừ khi nó hỏng tới mức bị từ chối. Ghi dung lượng từng file vào manifest.
- **L9 [Đã đọc]** `apps/assets/models.py:292-297`: `site_root_paths` chạy hai lần, thừa một truy vấn cho mỗi lần gọi `visible_to`. Không tăng theo số dòng.

## Nghi ngờ
- Tài khoản chỉ được kiểm lúc bắt đầu (`exporter.py:55`). Đăng nhập người khác trong cùng cửa sổ giữa chừng thì phần sau đọc bằng quyền khác. So số lượng bắt được phần lớn trường hợp, không bắt được nếu hai số bằng nhau.
- Nhãn "Tài Sản Cha" trong nhật ký cũ vẫn không được che (`messages.py:25`). Chưa rõ nhãn này có xuất hiện ở phiếu, yêu cầu hay chỉ ở tài sản.

## Lỗi của hai báo cáo trước

| Mã | Tình trạng |
|---|---|
| H1 xuất thiếu mà báo đủ | Đã sửa: lấy hết id, so với `search_count`, đối chiếu so `counts_before` |
| H2 chạy thử luôn báo 0 phiếu | Đã sửa, có test khi công tắc tắt |
| H3 cột bị bỏ không dấu vết | Đã sửa, có test cho mọi cột; còn L7 |
| M1 mất file khi chép | Đã sửa theo số lượng; còn L8 |
| M2 đối chiếu giấu liên kết bị bỏ | Đã sửa: có bảng đếm từng khoá ngoại |
| M3 luật ngưỡng 0 | Đã sửa: tắt và liệt kê |
| M4 nạp lại ghi đè | Sửa một phần, xem M4 |
| M5 bản ghi thiếu ở lượt xuất mới | Sửa một phần, xem M3 |
| M6 dừng máy, ngày bắt buộc trống | Đã sửa; còn L5 |
| L1, L4-L8 | Đã sửa |
| L2 che tên tài sản trong nhật ký | Đã sửa nhãn lặp; còn "Tài Sản Cha" |
| L3 luật chưa tới ngày bắt đầu | Hiện trong danh sách chạy thử |
| Tester 1-10 | Đã sửa, đều có test |

## Đã kiểm, không thấy lỗi
- **Chỉ đọc:** `call` là đường duy nhất gửi lệnh tới site cũ, kiểm tên lệnh trước khi gửi. Các đoạn mã còn lại chỉ đọc biến trong trang. Số lượt chặn việc lấy nhầm câu trả lời trước.
- **Xuất nối tiếp:** dòng ghi dở bị cắt và đọc lại; file tải dở nằm ở `.part`.
- **Ghép queryset bằng `|`:** SQL dùng `LEFT JOIN` tới tài sản nên không mất dự án dùng chung (Site hệ thống không có gốc). Không trùng dòng khi người dùng có hai Site lồng nhau. Chạy đúng với `select_related`, `order_by`, `none()`.
- **Dự án dùng chung:** người chưa có Site không thấy gì. Không có màn hình sửa dự án nên người dùng chưa tự biến dự án thành dùng chung được.
- **`project.site.is_system`:** không thêm N+1. `release_projects` và `release_plan_projects` đã nạp sẵn `project__site__root`; chỗ khác vốn đã đọc `project.site`.
- **Huỷ transaction:** lỗi giữa chừng và `--dry-run` đều xoá file đã ghi, trừ L4.
- **Migration:** cột mới cho phép trống, ràng buộc khớp model. Luật tần số 0 đang tắt không gây chia cho 0; bật lại phải qua kiểm tra của form. Lùi migration `planning/0004` sẽ lỗi nếu đã có luật thiếu điều kiện, nhưng `rollback.sh` không lùi DB.
- **Bộ định thời:** chạy thật vẫn xét công tắc ở `run_time_rules` và `retry_failed`; chỉ `pending()` bỏ qua, và chỉ lệnh chạy thử dùng nó.
- **floor-guard:** 3 cảnh báo, đều hợp lệ (hai hàm trừu tượng, một `noqa` có lý do).

## Thay đổi hành vi
- Người có Site thấy thêm dự án của Site hệ thống ở ô chọn, bộ lọc và nhật ký; trước đây chỉ người xem mọi Site thấy (`apps/assets/models.py:292`).
- Dự án dùng chung gắn được vào mọi tài sản và giữ lại khi chuyển tài sản; trước đây bị từ chối hoặc gỡ (`apps/workorders/services.py:37,46`).
- `run_scheduler --once --dry-run` liệt kê phiếu cả khi công tắc tắt; trước đây luôn 0 (`apps/planning/scheduler.py:31`).
- Luật thông số đang tắt được phép thiếu điều kiện; trước đây không (`apps/planning/rule_models.py:227`).

## Khoảng trống test

| Phần | Ưu tiên |
|---|---|
| Tên Site có ghi nhưng không khớp (M1); phiếu mang dự án của Site khác (M2) | Trung bình |
| Nạp lại sau khi quản trị đổi quyền, sau khi xoá phiếu, sau khi site cũ xoá luật (M3, M4) | Trung bình |
| `test_shared_projects`: người dùng thấy cả dự án riêng lẫn dùng chung | Thấp |
| `--name ..`, emoji ở mốc cắt, trình duyệt trả rỗng | Thấp |

## Điểm

| Tiêu chí | Điểm | Căn cứ |
|---|---:|---|
| Đúng đắn (25%) | 8,0 | Nạp lần đầu đúng; M3, M4 khi nạp lại |
| Bảo mật (25%) | 8,0 | Chỉ đọc chắc chắn; M1, M2 lộ tên dự án, M4 mở lại tài khoản |
| Dễ bảo trì (20%) | 9,0 | Bảng khai báo rõ, file nhỏ |
| Hiệu năng (15%) | 8,5 | Ghi theo lô; L9 nhỏ |
| Test (10%) | 8,0 | Phủ tốt dữ liệu bẩn; thiếu nhóm nạp lại. Chưa đo % |
| Phong cách (5%) | 9,0 | Thống nhất với kho |
| **Tổng** | **8,3** | **ĐẠT** |

## Câu hỏi cho người dùng
1. Dự án có ghi tên Site nhưng không khớp: để dùng chung, hay chỉ quản trị thấy?
2. Phiếu cũ mang dự án của Site khác: giữ hay bỏ dự án?
3. Có cần nạp lại vào DB đã có dữ liệu không? Nếu không, từ chối hẳn là cách sửa ngắn nhất cho M3 và M4.

## Xử lý sau review (2026-12-25)

- **M1:** 30/30 dự án thật có chữ ở ô Site nhưng không phải tên Site; người dùng đã duyệt để dùng chung. Đã sửa câu báo.
- **M2:** không xảy ra với dữ liệu thật vì không dự án nào gắn với một Site. Để nguyên.
- **M3, M4:** lệnh nạp từ chối DB đã nạp; chỉ `--again` mới chạy, dành cho DB thử. Lượt xuất thiếu luật cũng bị từ chối.
- **L1, L2, L3, L4, L7:** đã sửa. L1, L2, L3 có test.
- **L5, L6:** 0 dòng thật, để nguyên. **L8, L9:** để nguyên.
