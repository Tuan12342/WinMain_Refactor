# Quy tắc dùng chung: quyền, trạng thái, khoá trường

Bảng này là nguồn duy nhất cho code và test. Nhãn: [T] đã thử, [D] từ dữ liệu, [M] metadata, ⚠️ giả định.

## 1. Vai trò (FR-074) [M]

Bảo trì, vai trò trên gồm quyền vai trò dưới: Quản lý ⊃ Trưởng nhóm ⊃ Nhân viên bảo trì ⊃ Lãnh đạo (chỉ xem) ⊃ Nhân viên sản xuất ⊃ Khách.
Tài sản: Quản lý ⊃ Nhân viên ⊃ Khách.

| Đối tượng | Xem | Thêm | Sửa | Xoá |
|---|---|---|---|---|
| Tài sản | mọi vai trò | NV tài sản | NV tài sản | QL tài sản |
| Phiếu | mọi vai trò bảo trì | NV bảo trì, `plan_create` | NV bảo trì, `plan_create` | QL bảo trì |
| Yêu cầu | mọi vai trò bảo trì | mọi vai trò bảo trì | mọi vai trò bảo trì (theo khoá trường) | QL bảo trì |
| Kế hoạch, luật | mọi vai trò bảo trì | `plan_create` | `plan_create` | `plan_create` |
| Thông số | mọi vai trò | `meter_entry`, NV tài sản | như bên | `meter_entry` |
| Hướng dẫn, nhóm công việc | mọi vai trò bảo trì | `task_create` | `task_create` | `task_create` |
| Danh mục tài sản | mọi vai trò | QL bảo trì, NV tài sản, Quản trị | như bên | Quản trị |
| Sự kiện của tài sản | mọi vai trò | NV bảo trì, NV tài sản | như bên | QL bảo trì |
| Cấu hình chung | mọi vai trò bảo trì | – | QL bảo trì | – |
| Dự án | mọi vai trò bảo trì | Trưởng nhóm | Trưởng nhóm | QL bảo trì |
| Trạng thái phiếu, loại bảo trì | mọi vai trò | – | – | – |
| Danh mục còn lại, nhân viên, phòng ban, chức vụ ⚠️ | mọi vai trò | Quản trị | Quản trị | Quản trị |
| Site, người dùng | Quản trị (Site: mọi vai trò tài sản được xem) | Quản trị | Quản trị | không có nút xoá Site |

"Quản trị" không gồm vai trò bảo trì hay tài sản; cần xem phiếu thì gán thêm vai trò. ⚠️ Dòng "Danh mục còn lại": chưa đọc được quyền ở site cũ nên chọn mức hẹp nhất; đổi ở `apps/accounts/roles.py`.

**Mở màn hình danh mục, nhân viên, Site** (bạn chốt 28/12/2026): quyền "Xem" ở bảng trên chỉ để ô chọn trong form và bộ lọc dùng được. Mở được màn hình thì phải có quyền thêm hoặc sửa danh mục đó, hoặc là Quản trị. Mục Cấu hình vì vậy chỉ hiện với Quản trị; Quản lý bảo trì chỉ thấy Cấu hình chung. Hướng dẫn, nhóm công việc có lối vào ở menu Bảo trì, danh mục tài sản ở menu Tài sản.

17 quyền lẻ (số trong ngoặc là id nhóm ở site cũ, dùng khi chuyển dữ liệu):
`wo_to_draft`(132) `wo_open`(133) `wo_start`(134) `wo_request_close`(137) `wo_close`(138) `wo_bypass`(139) `wo_back_to_progress`(140) `wo_reopen`(141) `task_create`(144) `plan_create`(145) `meter_entry`(146) `wo_check_before_open`(148) `wo_check_before_close`(149) `wo_reassign_request`(150) `wo_reassign_approve`(151) `wor_enter_parts`(152) `plan_approve`(153).

## 2. Chuyển trạng thái phiếu (FR-031)

Số trạng thái dưới đây là **id** ở site cũ. `system_code` cũ khác: id 1→0, 2→1, 3→2, 4→3, 6→5, 7→7, 8→7, 9→8, 10→9 và tiếp tục như vậy tới 16→15. Không có id 5. Loại bảo trì cũng dùng id: Định kỳ 1, Đột xuất 3.

| Hành động | Từ | Đến | Quyền | Việc kèm theo | |
|---|---|---|---|---|---|
| check_before_open | 2, 4 | 15 | wo_check_before_open | | T |
| open | 15 | 1 | wo_open | | T |
| start | 1, 12, 13, 14 | 6 | wo_start | | T |
| request_close | 6 | 9 | wo_request_close | bắt buộc có ngày bắt đầu và kết thúc thực tế | T |
| close | 9 | 7 | wo_close | tiến độ 100; yêu cầu → closed; ghi lịch sử dừng máy | T |
| refuse_close | 9, 16 | 14 | wo_close (từ 16: wo_check_before_close ⚠️) | | T/⚠️ |
| check_before_close | 16 | 9 ⚠️ | wo_check_before_close | | M |
| bypass | mọi trạng thái trừ 4, 8 | 8 | wo_bypass | xác nhận; yêu cầu → closed (bạn chốt) | T |
| back_to_progress | 3, 7 | 6 | wo_back_to_progress | tiến độ 0; yêu cầu → requested; vô hiệu dòng dừng máy | T |
| reopen | 3, 7 | 1 | wo_reopen | như trên | T |
| to_draft | mọi trạng thái trừ 4 | 4 | wo_to_draft | xác nhận; rời 7/8 thì như trên | T |
| close_history | 2, 4 | 7 ⚠️ | wo_close | dùng nhập lịch sử máy; cần đủ hai ngày thực tế ⚠️ | M |
| request_reassign | 1, 6 | 11 ⚠️ | wo_reassign_request | | M |
| approve / refuse_reassign | 11 | 12 / 13 ⚠️ | wo_reassign_approve | | M |

Trạng thái 3 và 10 không có nút dẫn tới; giữ trong danh mục để nhận dữ liệu cũ. Từ 10 vẫn dùng được bypass và to_draft.

## 3. Trường phiếu bị khoá theo trạng thái (FR-033) [M]

| Trường | Khoá ở |
|---|---|
| Tên, tài sản, tài sản liên quan ⚠️ | 1, 3, 6–9, 11–16 |
| Ảnh, tiến độ | 3, 7–9, 11–16 |
| Hai ô tự động liên kết | 1, 3, 7, 8, 11–14 |
| Dự án | 3, 7–9, 11–14 |
| Loại bảo trì, ngày dự kiến | 1, 3, 6–9, 12–14 |
| Loại lỗi, mức độ lỗi, loại ngừng máy | 3, 7, 8, 12–14 |
| Ưu tiên, loại WO, tổng quan, hướng dẫn, dòng công việc | 3, 7–9, 12–14 |
| Người giải quyết | 3, 6–9, 12–14, 16 |
| Người nghiệm thu | 3, 7–9, 12–14, 16 |
| Nhà cung cấp | 7 |
| Ngày thực tế, tài liệu | 3, 7, 8, 12–14 |
| Ngày dừng máy, thời gian sửa | 1, 3, 7, 8, 12–14 |
| Nhóm công việc + nút cập nhật công việc | 1, 3, 7–9, 12–14 |
| Vật tư, chi phí khác, thông số khi thực hiện, người nhận email | 3, 7–9, 11–14 |
| Ghi chú hoàn thành, sự cố, nguyên nhân, giải pháp | không khoá |

Bật "tự động liên kết lịch sử dừng máy" thì ngày bắt đầu, kết thúc dừng máy và thời gian sửa là bắt buộc.
In M1, M2 ẩn ở 2, 3, 4, 7, 8, 15.

## 4. Bộ lọc và màu cố định [M]

- Chưa hoàn thành: trạng thái không phải 7, 8 (KB-07). Đã hoàn thành: 7, 8.
- Quá hạn: kết thúc dự kiến ≤ 00:00 hôm nay **và** thuộc nhóm chưa hoàn thành.
- Của tôi: người giải quyết là nhân viên gắn với tài khoản đang đăng nhập.
- Phiếu tồn từ web cũ là ngoại lệ của ba bộ lọc trên và của màu dòng, xem KB-12.
- Màu dòng, xét theo thứ tự: xanh dương = trạng thái 2; xanh lá = trạng thái 1, `generated_open`, còn hạn; đỏ = quá hạn, không `generated_open`; tím = quá hạn, có `generated_open`. Đỏ và tím bỏ qua 2, 7, 8. Luôn kèm chữ ("Quá hạn").

## 5. Khác biệt có chủ ý

Danh sách ngoại lệ của SC-001. Thêm khác biệt mới thì thêm dòng ở đây.

| Mã | Site cũ | Web mới | Căn cứ |
|---|---|---|---|
| KB-01 | Cho ngày kết thúc trước ngày bắt đầu, giờ công âm | Chặn ở form và DB | Bạn chốt 23/12/2026 |
| KB-02 | Mở lại phiếu, dòng dừng máy vẫn còn | Vô hiệu; đóng lại thì cập nhật và dùng lại dòng cũ | Bạn chốt 23/12/2026 |
| KB-03 | Admin chỉ thấy Site được gán | Quản trị thấy mọi Site để quản lý được | Bạn chốt 25/12/2026 |
| KB-04 | Luật thông số chỉ ghi tài sản + ĐVT | Chỉ rõ thông số | Bạn chốt 25/12/2026 |
| KB-05 | −1 nghĩa là dùng của kế hoạch | Để trống | Bạn chốt 25/12/2026 |
| KB-06 | Mật khẩu cũ | Đặt lại ở lần đăng nhập đầu | Không chuyển được mật khẩu |
| KB-07 | Phiếu đã huỷ có tiến độ dưới 100% nằm mãi trong Chưa hoàn thành, Quá hạn | Bỏ phiếu 7, 8 khỏi hai danh sách này | Bạn chốt 23/12/2026 |
| KB-08 | Chưa rõ có buộc duyệt lại không | Sửa lịch, ngưỡng hoặc thêm luật thì kế hoạch về "chưa duyệt" | Bạn chốt 23/12/2026 |
| KB-09 | Biểu đồ nhiều thông số vẽ chung một trục đứng, chỉ vẽ chênh lệch | Mỗi đơn vị một khung, chung trục thời gian; chọn xem giá trị hoặc chênh lệch | Bạn chốt 25/12/2026 |
| KB-10 | M5: ô "Ngày Tới Hạn" lại in ngày bắt đầu dự kiến | In ngày kết thúc dự kiến, đúng tên cột và giống M3 | Bạn chốt 24/12/2026 |
| KB-11 | Báo cáo tuổi thọ in logo của một đơn vị khác và lỗi 500 khi tài sản thiếu ngày | In logo VICEM Bút Sơn như các mẫu khác; thiếu ngày thì để trống ô | Bạn chốt 24/12/2026 |
| KB-12 | Phiếu cũ chưa đóng lẫn với việc đang làm; Chờ duyệt hiện phiếu của mọi người | Phiếu tồn có tab riêng, không tô màu, rời Của tôi, Chưa hoàn thành, Quá hạn, Chờ tôi duyệt cho tới lần chuyển trạng thái đầu tiên; vẫn có trong Tất cả và báo cáo. Chờ tôi duyệt chỉ gồm phiếu ghi tên người xem hoặc chưa ghi ai | Bạn chốt 28/12/2026 |

## 6. Quy tắc đã chốt và phần còn là giả định

Bạn chốt 23/12/2026:
1. Huỷ phiếu (8) thì yêu cầu liên quan chuyển `closed`.
2. Hệ thống ngừng qua nhiều kỳ: chỉ sinh 1 phiếu cho kỳ gần nhất, ghi số kỳ bỏ qua vào nhật ký.
3. Luật thông số: còn phiếu chưa đóng của cùng luật thì không tạo thêm, chỉ ghi nhật ký.
4. Luật thường được dùng một lần rồi xoá; xoá luật không ảnh hưởng phiếu đã sinh.

⚠️ Còn là giả định, sửa ở một chỗ nếu sai:
1. Luật thời gian động: kỳ kế tiếp tính từ ngày kết thúc thực tế; còn phiếu chưa đóng thì chưa sinh tiếp. Phiếu bị huỷ hoặc xoá thì tính từ lúc huỷ hoặc xoá.
2. Tên phiếu sinh từ luật lấy tên luật.
3. Bộ lọc "Công việc hàng ngày, tuần, tháng, năm" lấy phiếu có ngày bắt đầu dự kiến trong ngày, tuần, tháng, năm hiện tại.
4. Bình luận và theo dõi chỉ cần quyền xem; đính kèm file cần quyền sửa.
5. Các dòng ⚠️ ở mục 2 (phân công lại, trạng thái 16, `close_history`).
6. Tài sản liên quan không có trong bảng khoá của site cũ; cho khoá cùng lúc với Tài sản.
7. Lịch sử dừng máy chỉ ghi khi phiếu sang 7 (Hoàn thành). Huỷ phiếu (8) không ghi, và vô hiệu dòng đã có.
8. Mỗi lần đổi trạng thái gửi một email cho người nhận đã chọn, người giải quyết và người nghiệm thu, nếu bật trong Cấu hình chung.
9. Đơn vị giờ/phút trong Cấu hình chung áp cho các khoảng thời gian tính ra trên form phiếu. Ô nhập, danh sách và Excel luôn dùng giờ.
10. Sửa nguyên nhân, giải pháp sau khi đóng phiếu thì dòng lịch sử dừng máy còn hiệu lực đổi theo.
11. Yêu cầu sửa chữa: mọi vai trò bảo trì được gửi; tạo phiếu, huỷ, nhập phần giải quyết cần từ Nhân viên bảo trì (quyền lập phiếu). Người gửi tự đưa được yêu cầu của mình từ chờ duyệt về nháp.
12. Yêu cầu đã huỷ không mở lại được, giống site cũ: không có nút nào.
13. Mỗi lần yêu cầu đổi tình trạng gửi email cho người được chọn, người phát hiện và người giải quyết, nếu bật trong Cấu hình chung.
14. Sinh phiếu không chép file đính kèm; phiếu có liên kết về yêu cầu để xem ảnh.
15. Email của phiếu và yêu cầu bỏ qua người có tài khoản nhưng không thấy tài sản đó. Nhân viên không có tài khoản vẫn nhận.
16. Ai có quyền sửa, kể cả Khách, sửa và gửi được yêu cầu của người khác trong cùng Site, như site cũ (bạn chốt 24/12/2026).
17. Thông số đã có lần đọc thì không đổi tài sản, đơn vị tính (bạn chốt 24/12/2026) và không xoá được, chỉ tắt. Tài sản có thông số thì không xoá được.
18. Một tài sản không thêm được hai thông số cùng tên, vì file CSV chỉ ra thông số bằng tài sản và tên. Dữ liệu cũ trùng tên vẫn giữ.
19. Nhân viên tài sản nhập thêm lần đọc nhưng không sửa, xoá; sửa và xoá cần `meter_entry`. Sửa, xoá được ghi vào nhật ký thông số.
20. Ngày đọc sớm hơn lần trước thì nhắc nhưng vẫn lưu; ngày trong tương lai không chặn, như site cũ.
21. Nhập CSV lần đọc: mỗi thông số chỉ xét luật với giá trị cuối cùng trong file, không sinh phiếu cho các dòng trước (bạn chốt 24/12/2026).
22. Phiếu đã hoàn thành (7) không xoá được vì là lịch sử bảo trì. Phiếu trạng thái khác thì Quản lý bảo trì xoá được; yêu cầu gốc trở về Mới.
23. Dự án của kế hoạch không bắt buộc. Dự án không khớp Site của tài sản thì phiếu sinh ra không có dự án, lý do ghi trong nhật ký. Dự án thuộc Site hệ thống là dự án dùng chung: gắn được vào mọi tài sản, ai được gán Site đều thấy (bạn chốt 25/12/2026).
24. Kế hoạch đã sinh phiếu thì không xoá được, chỉ huỷ duyệt.
25. Đổi tài sản của kế hoạch, hoặc bật lại một luật đang tắt, cũng phải duyệt lại (mở rộng KB-08). Tắt luật thì không.
26. Không duyệt được kế hoạch không có luật nào đang bật.
27. Kế hoạch chưa có ảnh và giờ công dự kiến như form cũ.
28. Lịch chỉ tính lại khi chính luật đó đổi lịch. Luật không bị sửa mà tới kỳ trong lúc kế hoạch chờ duyệt lại thì khi duyệt vẫn sinh 1 phiếu cho kỳ gần nhất; trang xem trước nêu rõ (người dùng chốt 2026-12-24).
29. Sửa giá trị hoặc xoá lần đọc đã làm luật `mỗi` sinh phiếu thì mốc kế tiếp tính lại theo giá trị đúng. Sửa lịch của luật thời gian thì kỳ sinh nhầm nằm quá xa trong tương lai không còn giữ chỗ.
30. Thông số đang có luật thì không đổi tài sản, đơn vị tính.
31. Một kỳ cộng số kỳ sinh trước tối đa 20 năm.
32. Tài sản ở trạng thái có bật "chặn tự sinh phiếu" (mặc định: Ngừng sử dụng) thì không luật nào sinh phiếu cho nó, lý do ghi trong nhật ký; dùng lại thì tiếp tục từ kỳ chưa tới hạn gần nhất, không sinh bù kỳ đã qua. Chỉ xét chính tài sản đó, không xét tài sản cha (người dùng chốt 2026-12-24).
33. M3, M4 lọc theo ngày bắt đầu dự kiến, M5 theo ngày kết thúc thực tế, tính cả ngày đầu và ngày cuối. Phiếu thiếu ngày đó không nằm trong báo cáo; trang xem trước và file ghi rõ số phiếu bị bỏ.
34. M4 không bắt chọn trạng thái, như form của site cũ; để trống là mọi trạng thái. M3, M5 chọn sẵn mọi trạng thái được phép.
35. "Số Giờ Ước Tính" (M3, M5) và "Thời gian dự kiến" ở đầu M1 = kết thúc dự kiến − bắt đầu dự kiến, tính bằng giờ, khớp file mẫu lấy từ site cũ.
36. Báo cáo tuổi thọ gồm thiết bị và công cụ trong cả nhánh của tài sản cha, không gồm vị trí. "Đến 5 năm" lấy tới đúng 5 năm 0 tháng. "Nguồn cung cấp" lấy nhà cung cấp: site cũ đọc trường "Mục Đích Sử Dụng", trường này không có trong dữ liệu mới.
37. Phiếu đột xuất in kèm M2 là phiếu loại "Đột xuất" của đúng tài sản đó, không gồm tài sản con.
38. Ô "Chờ tôi duyệt" theo quyền: trạng thái 15 cho người có quyền mở phiếu, 9 cho người có quyền đóng phiếu; không xét ô Người nghiệm thu.
39. Mọi lần xuất Excel, in PDF ghi người xuất, điều kiện, số dòng. Quản trị xem ở Cấu hình → Nhật ký xuất file.
