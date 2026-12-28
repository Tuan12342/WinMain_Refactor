# Dễ sử dụng hơn: so web cũ với web mới, đề xuất Bảng kế hoạch tuần

Ngày: 2026-12-28. Trạng thái: người dùng đã chốt hướng, chưa làm.
Khác với `brainstorm-261228-0845-ui-redesign-vicem-brand.md` (đang làm ở nhánh `feat/ui-redesign-vicem-brand`): báo cáo đó lo hình thức và bố cục, báo cáo này lo số thao tác.

## Cách xem

- Web cũ: người dùng tự đăng nhập, tôi mở và xem bằng tài khoản quản trị. Không tạo, sửa, xoá, chuyển trạng thái.
- Web mới: mã nguồn, ảnh e2e, và số tổng đọc từ DB web thật ở chế độ chỉ đọc. Chưa bấm thử web mới bằng tài khoản từng vai.
- Chưa có góp ý của người dùng cuối. Mọi nhận định về ý muốn của họ là suy ra từ dữ liệu.

## Số liệu web thật, 2026-12-28

| Đo | Kết quả |
|---|---|
| Phiếu thuộc dự án "Kế hoạch tuần" | 2.154 / 2.240 (96%) |
| Phiếu giao cho cùng một đầu mối (xưởng sửa chữa) | 2.159 |
| Phiếu tạo theo năm | 2021: 1.152 · 2022: 690 · 2023: 239 · 2024: 52 · 2025: 14 |
| Số việc trong một kế hoạch tuần | trung vị 3, p90 là 10 |
| Phiếu tuần có thiết bị khác thiết bị của kế hoạch | 1.946 |
| Phiếu mở đang quá hạn | 929 / 931; 928 phiếu trễ hơn 1 năm |
| Phiếu ở "Chờ duyệt đóng" (trạng thái 9) | 403; 399 phiếu đã đủ ngày thực tế |
| Phiếu có nguyên nhân, giải pháp, sự cố | 0 (web cũ: 1 trên 3.000) |
| Phiếu có ghi chú hoàn thành | 4 |
| Phiếu có dòng công việc / vật tư / chi phí | 2 / 10 / 0 |
| Luật thời gian còn hiệu lực | 3 / 171 đang bật |
| Tài khoản đã đăng nhập web mới | 4 / 141; đầu mối nhận 2.159 phiếu chưa đăng nhập |
| Phiếu, yêu cầu mới từ ngày chuyển (25/12) | 0 |
| Tài khoản không có Site (không thấy tài sản nào) | 9 |

Người dùng cho biết hiện các xưởng lập kế hoạch tuần bằng giấy, Zalo, họp miệng.

## Kết luận

Đơn vị làm việc thật là **danh sách việc trong tuần của một xưởng**, không phải từng phiếu. Cả hai web đều bắt làm từng phiếu. Đổi màu và bố cục không giải quyết điều này. Đối thủ của web mới là một tin nhắn Zalo, không phải web cũ.

## So sánh

| Việc | Web cũ | Web mới | Còn vướng |
|---|---|---|---|
| Lập kế hoạch tuần | Tạo kế hoạch, thêm từng dòng lịch, duyệt | Như cũ, mỗi việc một trang "Thêm luật thời gian" 21 ô | Phải nhập tần suất, đơn vị, kỳ sinh trước cho việc chỉ làm một lần |
| Duyệt, đóng | Từng phiếu | Từng phiếu; không có thao tác hàng loạt | 5 lần chuyển trạng thái, 5 quyền khác nhau cho mỗi việc |
| Quá hạn | Hơn 1.500 phiếu | 929 phiếu | Danh sách không còn nghĩa |
| Chờ tôi duyệt | Không có | Lọc theo quyền, không theo người nghiệm thu ghi trên phiếu | Người có quyền thấy cả phiếu của người khác |
| Form phiếu | Khoảng 40 ô, 8 tab | Hơn 30 ô, 7 tab | Phần lớn ô chưa từng được điền |
| Danh sách phiếu | 15 cột, phải mở nhóm, cả dòng chữ đỏ | 15 cột | Đang sửa ở nhánh giao diện |
| Ngôn ngữ, lỗi | Lẫn tiếng Anh, có lúc hiện lỗi JavaScript | Tiếng Việt, báo lỗi rõ | Không |
| Điện thoại | Không dùng được thực tế ⚠️ | Dùng được | Form phiếu dài |
| Gửi yêu cầu | Khoảng 20 ô | 8 ô, chụp ảnh ngay | Ổn, không cần làm lại |

Web mới đã hơn ở: thanh tìm và lọc, gửi yêu cầu, báo lỗi, điện thoại, bảng làm việc. Web cũ hơn ở một điểm nên lấy lại: thanh các bước trên yêu cầu sửa chữa; nhánh giao diện đang thêm cho phiếu, nên làm cả cho yêu cầu.

## Quyết định (người dùng chốt 2026-12-28)

- **chosen_direction**: Bảng kế hoạch tuần.
- **Phiếu cũ**: tách riêng thành "Tồn từ web cũ", không đổi trạng thái.
- **Bước duyệt của việc tuần**: duyệt cả tuần, đóng cả loạt.
- **stack_choice**: giữ Django + HTMX + Tabler, dùng bộ màu và khung của nhánh giao diện.

## Yêu cầu

### P1. Bảng kế hoạch tuần

- **FR-WK-1** Một màn hình cho một xưởng và một tuần. Mở ra là tuần này của xưởng mình; có nút tuần trước, tuần sau.
- **FR-WK-2** Mỗi dòng một việc: Thiết bị, Nội dung, Mảng (cơ khí, điện...), Ngày làm. Chỉ Thiết bị và Nội dung bắt buộc. Các ô khác lấy mặc định của tuần: người giải quyết, người nghiệm thu, ưu tiên, dự án "Kế hoạch tuần", hạn là cuối tuần.
- **FR-WK-3** Enter thêm dòng mới, không tải lại trang. Trên điện thoại mỗi dòng thành một khối.
- **FR-WK-4** Dán nhiều dòng chữ (từ Zalo, Excel): mỗi dòng thành một việc, người dùng chọn thiết bị cho từng dòng. Không tự đoán thiết bị.
- **FR-WK-5** Chép việc chưa xong, hoặc cả danh sách, từ tuần trước.
- **FR-WK-6** Gửi duyệt cả tuần. Người có quyền duyệt bấm một lần, mọi việc thành phiếu "Mở". Trả lại được kèm lý do.
- **FR-WK-7** Thêm việc sau khi đã duyệt được: dòng mới ghi "phát sinh" và chờ duyệt riêng, không kéo cả tuần về chưa duyệt.
- **FR-WK-8** Xưởng sửa chữa tích xong từng dòng; ngày thực tế lấy sẵn ngày làm, sửa được; một ô "Kết quả, nguyên nhân" không bắt buộc.
- **FR-WK-9** Người nghiệm thu chọn nhiều dòng rồi đóng một lần; từ chối thì từng dòng, có lý do.
- **FR-WK-10** In cả tuần ra một trang A4 để dán bảng hoặc họp.

### P1. Phiếu cũ

- **FR-OLD-1** Phiếu nạp từ web cũ và chưa đóng vào mục "Tồn từ web cũ", rời Quá hạn, Của tôi, Chờ tôi duyệt, Chưa hoàn thành và các ô trang chủ. Vẫn có trong Tất cả phiếu và báo cáo.
- **FR-OLD-2** Có ai chuyển trạng thái một phiếu tồn thì phiếu đó trở lại các danh sách thường.

### P2. Bớt rối

- **FR-EZ-1** "Chờ tôi duyệt" mặc định chỉ gồm phiếu ghi tên tôi là người nghiệm thu, có công tắc "Tất cả phiếu tôi được duyệt".
- **FR-EZ-2** Form phiếu: các ô hiếm dùng (dừng máy, chi phí, thông số, email, tài sản liên quan, hình ảnh) gập vào "Thêm thông tin"; đã có dữ liệu thì tự mở.
- **FR-EZ-3** Tách lời trên kế hoạch định kỳ: "Lịch lặp lại" thay cho "luật thời gian". Cảnh báo ở trang chủ của Quản lý khi lịch hết hạn (hiện 168/171).
- **FR-EZ-4** Trang trạng thái hệ thống liệt kê tài khoản chưa đăng nhập và chưa có Site.

### Ngoài phần mềm, nên làm trước

1. Cho đầu mối xưởng sửa chữa và người lập kế hoạch của 1 xưởng đăng nhập, gán Site cho 9 tài khoản còn thiếu.
2. Ngồi xem 2-3 người lập kế hoạch tuần làm thật 15 phút, mang bản giấy của tuần gần nhất. Đây là chỗ thiếu bằng chứng lớn nhất.
3. Chạy thử 1 xưởng trong 2 tuần rồi mới mở rộng.

## Tiêu chí nghiệm thu

- **SC-WK-1** Người mới, không hướng dẫn, lập xong tuần 10 việc trong 5 phút.
- **SC-WK-2** Duyệt tuần 10 việc: 1 lần bấm và 1 lần xác nhận. Đóng 10 việc: tối đa 12 lần bấm.
- **SC-WK-3** Phiếu sinh ra có đủ thiết bị, người giải quyết, người nghiệm thu, hạn; báo cáo hiện có đếm đúng.
- **SC-WK-4** Ở 375px không cuộn ngang; thêm và tích xong một việc được trên điện thoại.
- **SC-OLD-1** Ngày bật tính năng, Quá hạn còn đúng số phiếu không phải từ web cũ; tổng ở Tất cả phiếu không đổi.
- **SC-USE-1** Sau 2 tuần chạy thử, từ 80% việc trong bản giấy của xưởng thử có trên web. Không đạt thì dừng, hỏi lý do trước khi làm tiếp.

## Phương án đã cân nhắc

| Phương án | Được | Mất |
|---|---|---|
| **Bảng kế hoạch tuần** (chọn) | Đúng cách người dùng làm việc; bớt nhập nhiều nhất | Thêm bảng dữ liệu và luồng duyệt riêng |
| Chỉ thao tác hàng loạt | Ít việc hơn | Nhập vẫn chậm, người dùng ở lại với Zalo |
| Chỉ đổi giao diện | Đang làm sẵn | Không đổi số thao tác |

Gợi ý dữ liệu cho `/plan`: thêm hai bảng (tuần của xưởng, dòng việc); duyệt thì mỗi dòng sinh một phiếu. Không dùng lại Kế hoạch bảo trì + luật thời gian, vì luật được thiết kế cho việc lặp lại và sửa luật là phải duyệt lại cả kế hoạch. Kế hoạch bảo trì giữ nguyên cho việc định kỳ.

## Soát theo vai

| Vai | Điểm cần giữ |
|---|---|
| Bảo mật | Thao tác hàng loạt kiểm quyền và Site cho từng dòng ở máy chủ; dòng không đủ quyền thì báo, không bỏ qua im lặng |
| Vận hành | Có migration trên DB thật: sao lưu trước, thử trên bản sao |
| Người dùng cuối | Gõ được bằng ngón tay; mất mạng giữa chừng không mất dòng đã gõ |
| Kiểm soát nội bộ | Bỏ 2 bước giữa nhưng vẫn ghi ai duyệt mở, ai đóng, lúc nào |
| YAGNI | Chưa làm: tự đoán thiết bị, nhắn Zalo, kéo thả, biểu đồ Gantt |

## Rủi ro

| Rủi ro | Điểm | Cách giảm |
|---|---|---|
| Vẫn không ai dùng, vì lý do không nằm ở phần mềm | 3×3=9 | Quan sát và chạy thử 1 xưởng trước; SC-USE-1 là điểm dừng |
| Đụng nhánh giao diện đang sửa khung danh sách và tab | 3×2=6 | Bắt đầu sau khi nhánh đó xong phase 2 và được gộp |
| Rút bước duyệt trái quy định nội bộ của công ty | 2×3=6 | Hỏi phòng quản lý bảo trì trước khi làm |
| Tách phiếu tồn làm báo cáo lệch | 2×2=4 | Báo cáo không đổi cách đếm; có test |

## Thứ tự đề nghị

1. FR-OLD, FR-EZ-1: nhỏ, thấy lợi ngay.
2. Quan sát người dùng, chốt lại FR-WK.
3. FR-WK-1..9, chạy thử 1 xưởng.
4. FR-WK-10, FR-EZ-2..4.

## Chưa rõ

1. Ai lập, ai duyệt kế hoạch tuần ở từng xưởng; có xưởng nào cần 2 cấp duyệt không.
2. Vì sao số phiếu giảm từ 2022. Số liệu cho thấy có giảm, không cho biết lý do.
3. Bỏ 2 bước giữa có trái quy định nội bộ không.

`decision-handoff.json` không sửa, vì đang giữ quyết định của P1 và một phiên khác đang dùng plan giao diện.
