# Đặc tả tính năng: WinMain CMMS (dựng lại)

Nguồn: khảo sát site cũ `WinMain CMMS` (OpenERP 7), ngày 23/12/2026.
Chi tiết từng cột, field, nút: `plans/261223-0939-workflow-init/discovery/site/screen-catalog.md` và `field-dictionary.csv`.

Nhãn bằng chứng: **[T]** đã chạy thử trên bản ghi ZZTEST · **[D]** suy ra từ dữ liệu thật · **[M]** đọc từ metadata/layout, chưa chạy · **⚠️** suy đoán.

## 1. Bối cảnh

Phần mềm quản lý bảo trì (CMMS) cho Công ty CP Xi Măng ViCem Bút Sơn. Vòng nghiệp vụ chính:

`Tài sản → Kế hoạch / Yêu cầu sửa chữa / Thông số vượt ngưỡng → Phiếu công việc (WO) → Thực hiện → Duyệt đóng → Lịch sử & báo cáo`

Giao diện tiếng Việt (có thêm tiếng Anh), ngày `dd-mm-yyyy`, phân cách nghìn `,`, tiền VND, múi giờ Asia/Ho_Chi_Minh.

## 2. Phạm vi theo mức sử dụng thật

| Nhóm | Màn hình | Dữ liệu admin thấy | Ưu tiên |
|---|---|---|---|
| Tài sản | Cây tài sản (vị trí, thiết bị, CCDC), danh mục, mã vị trí, phụ tùng trên thiết bị | 3.573 tài sản, sâu tới 9 cấp; 509 dòng phụ tùng | P1 |
| Phiếu công việc | Tất cả, của tôi, chưa/đã hoàn thành, quá hạn, theo ngày | 2.999 phiếu | P1 |
| Yêu cầu sửa chữa | Gửi yêu cầu, giải quyết yêu cầu | 84 | P1 |
| Kế hoạch bảo trì | Kế hoạch + luật thời gian/thông số/sự kiện | 579 kế hoạch; 246 luật thời gian; 730 luật thông số | P1 |
| Thông số | Thông số, lịch sử, 2 biểu đồ | 794 thông số; 2.372 lần đọc | P1 |
| Người dùng, quyền, Site | Người dùng, nhân viên, phòng ban, chức vụ, Sites | 141 user; 140 nhân viên; 20 phòng ban; 19 site | P1 |
| Báo cáo & in | 3 báo cáo công việc, tuổi thọ thiết bị, phiếu in | 12 mẫu in | P1 |
| Vật tư | Danh mục vật tư, nhóm, ĐVT, BOM | 26.354 vật tư; 286 BOM | P2 |
| Tài liệu, dự án, hướng dẫn công việc | | 75 tài liệu; 30 dự án; 11 công việc; 8 nhóm | P2 |
| Có menu nhưng chưa từng có dữ liệu | Sự cố thường gặp, phân tích sự cố, lịch sử dừng máy, nhóm email, mục đích sử dụng, hiệu chuẩn, bảo hành | 0 | P3 |
| Cài nhưng ẩn với admin | Bán hàng, CRM, kế toán, mua hàng (PO), nhập/xuất kho, dự án Odoo, khảo sát, cổng thông tin, SMS, bảo hiểm, IT helpdesk, nhập tồn kho SAP | 0 giao dịch | P4, có làm (chốt 23/12/2026) |

## 3. Yêu cầu chức năng

### 3.1 Site và phạm vi dữ liệu
- **FR-001** Mỗi Site có một tài sản gốc và danh sách user. User chỉ thấy tài sản, WO, yêu cầu nằm trong cây của các Site được gán. **[T]**
- **FR-002** Site "No Site" là bản ghi hệ thống: không sửa được tên và gốc; Site không xoá được từ giao diện. **[M]**

### 3.2 Tài sản
- **FR-010** Cây tài sản nhiều cấp, 3 lớp: Cơ sở vật chất/Vị trí (1), Thiết bị (2), Dụng cụ (3), lấy theo mã hệ thống của danh mục. Mỗi lớp có menu và form riêng. **[T]**
- **FR-011** Tên hiển thị = đường dẫn đầy đủ `Cha / Con`. **[T]**
- **FR-012** Trường chính: mã, mã phụ, serial, model, xuất xứ, mã vạch, loại, mức quan trọng A/B/C, trạng thái, bộ phận quản lý, vị trí chi tiết, gian/dòng/kệ, NSX, NCC, 4 ảnh, ngày mua, ngày sản xuất, ngày bắt đầu sử dụng, thời gian sử dụng (ngày), số năm khấu hao. **[M]**
- **FR-013** Báo cáo tuổi thọ tự tính "Đã sử dụng" (từ ngày sử dụng) và "Tuổi thọ" (từ ngày sản xuất) theo số ngày (người dùng chốt 2026-12-29, trước đó là `năm.tháng`); ví dụ 23/06/2021 tới 23/12/2026 → 2.009. Danh sách và trang chi tiết hiện "Ngày bắt đầu sử dụng" và "Ngày bảo trì" = ngày bắt đầu sử dụng + thời gian sử dụng (số ngày nhập cho từng tài sản); thiếu một trong hai thì để trống (chốt 2026-12-29). **[T]**
- **FR-014** Sau khi tạo, "Tài sản cha" bị khoá; muốn đổi phải dùng wizard "Thay Đổi Vị Trí" (đích, mã vị trí mới, ngày, người chịu trách nhiệm, lý do) và lưu lịch sử. **[M]** Server có kiểm tra vị trí đích hợp lệ. **[T]**
- **FR-015** Tab: tổng quát, tài sản con, hiệu chuẩn, vật tư + BOM (nút cập nhật vật tư từ BOM), thông số/sự kiện, bảo hành, nhân viên, tài liệu, lịch sử (vật tư đã dùng/dự kiến, kế hoạch, WO mở/đóng, chi phí, đổi vị trí). **[M]**
- **FR-016** Trạng thái: Đang bảo hành, Đang sử dụng, Ngừng sử dụng, Đang hiệu chuẩn/kiểm định. **[D]**

### 3.3 Yêu cầu sửa chữa (WOR)
- **FR-020** Trạng thái: `draft → new → requested → closed`; từ `new` có thể Huỷ hoặc Trở về nháp. Còn trạng thái `inprogress` trong danh sách, chưa thấy nút dẫn tới. **[T/M]**
- **FR-021** Bắt buộc: tài sản, tên, ngày phát sinh, người phát hiện, loại lỗi, nội dung bất thường. **[M]**
- **FR-022** Form "Gửi" chỉ cho người gửi nhập; form "Giải quyết" mở thêm người giải quyết, ngày dự kiến, hướng dẫn, ý kiến xử lý khi ở `new`. **[M]**
- **FR-023** "Tạo & Gửi Phiếu" sinh WO trạng thái 2 (Đột xuất), chép tên, tài sản, ưu tiên, loại lỗi, người giải quyết, ngày dự kiến, thời gian dừng máy, vật tư; nội dung → Tổng quan, hướng dẫn → Hướng dẫn công việc; hai bên liên kết nhau. **[T]**
- **FR-024** Đóng WO thì WOR chuyển `closed`; đưa WO ra khỏi trạng thái đóng thì WOR về `requested`. **[T]**

### 3.4 Phiếu công việc (WO)
- **FR-030** Mã tự sinh `WO` + 2 số năm + 5 số chạy liên tục, không reset theo năm (`WO2605151`). **[T/D]**
- **FR-031** Bảng trạng thái và nút (mỗi nút có một nhóm quyền riêng):

| Nút | Hiện ở trạng thái | Kết quả | |
|---|---|---|---|
| Xác nhận đã kiểm tra, gửi duyệt mở | 2, 4 | 15 | T |
| Xác nhận phiếu (Mở) | 15 | 1 | T |
| Thực hiện bảo trì | 1, 12, 13, 14 | 6 | T |
| Gửi yêu cầu đóng | 6 | 9 | T |
| Xác nhận đóng | 9 | 7, tiến độ = 100% | T |
| Từ chối đóng | 9, 16 | 14 | T (từ 9) |
| Đã kiểm tra, gửi duyệt đóng | 16 | 9 ⚠️ | M |
| Huỷ phiếu (bỏ qua) | mọi trạng thái trừ 4, 8 | 8 | T |
| Trở về thực hiện / Mở lại phiếu | 3, 7 | 6 / 1, tiến độ = 0 | T |
| Trở về nháp | mọi trạng thái trừ 4 | 4 | T |
| Đóng phiếu lịch sử máy | 2, 4 | 7 ⚠️ | M |
| Đề xuất phân công lại | 1, 6 | 11 ⚠️ | M |
| Đã phân công lại / Từ chối | 11 | 12 / 13 ⚠️ | M |

Mã: 1 Mở · 2 Yêu cầu đột xuất, chờ kiểm tra · 3 Tạm dừng · 4 Yêu cầu định kỳ, chờ kiểm tra · 6 Đang thực hiện · 7 Đóng, hoàn thành · 8 Đóng, không hoàn thành · 9 Chờ duyệt đóng · 10 Đợi vật tư · 11 Đợi phân công lại · 12 Đã phân công lại · 13 Từ chối phân công lại · 14 Từ chối duyệt đóng · 15 Đã kiểm tra, chờ mở · 16 Chờ duyệt đóng (lần 1).

- **FR-032** Không cho gửi đóng khi thiếu ngày bắt đầu hoặc ngày kết thúc thực tế. **[T]**
- **FR-033** Field khoá dần theo trạng thái (đủ điều kiện trong catalogue). **[M]**
- **FR-034** Giờ thực tế = kết thúc − bắt đầu; giờ dừng máy = đến − từ. Đơn vị giờ/phút theo cấu hình chung. **[T]**
- **FR-035** Chi phí = vật tư (SL × giá) + chi phí khác (SL × đơn giá), tách dự kiến và thực tế. **[T]**
- **FR-036** Bật "Tự động liên kết lịch sử dừng máy" thì khi đóng sẽ tạo 1 dòng lịch sử (giờ dừng, thời gian sửa, nguyên nhân, cách khắc phục, người giải quyết); đóng lại không tạo trùng. **[T]**
- **FR-037** Chọn nhóm công việc rồi bấm "Cập nhật công việc chi tiết" để sinh các dòng công việc. **[M]** Khi gọi thử qua API, dòng được tạo nhưng chưa thấy gắn vào phiếu; chưa kiểm tra trên giao diện. **[T]**
- **FR-038** Dùng vật tư trên WO **không** trừ tồn kho. **[T]**
- **FR-039** Hiển thị kanban, danh sách tô màu theo trạng thái/quá hạn, lịch, biểu đồ, form; 20 kiểu nhóm; lọc ngày/tuần/tháng/năm. **[M]**

### 3.5 Kế hoạch bảo trì
- **FR-040** Kế hoạch phải được **phê duyệt** thì luật mới sinh phiếu. Kế hoạch ZZTEST chưa duyệt không sinh phiếu nào **[T]**; chiều ngược lại (duyệt xong thì sinh) chưa thử được **[D]**.
- **FR-041** Luật thời gian: tần suất + đơn vị (phút…năm), ngày bắt đầu, ngày hết hạn hoặc không giới hạn, cố định/động, số chu kỳ sinh trước, tuỳ chọn sinh ở trạng thái Mở. **[M]**
- **FR-042** Bộ định thời chạy 10 phút/lần. Phiếu sinh trước hạn đúng số chu kỳ đã đặt (luật tuần: tạo 22/12 cho hạn 29/12), trạng thái 4, hoặc 1 nếu bật tuỳ chọn. **[D]**
- **FR-043** Luật thông số: "mỗi N đơn vị" hoặc "khi lớn hơn/nhỏ hơn ngưỡng"; phiếu ghi lại giá trị lúc vượt. Thực tế gần như chỉ dùng loại vượt ngưỡng (độ rung, nhiệt độ). **[D]**
- **FR-044** Luật sự kiện: ghi nhận sự kiện trên tài sản thì sinh phiếu. **[M]**
- **FR-045** Mỗi luật có thể ghi đè thông tin chung của kế hoạch; giá trị −1 nghĩa là dùng của kế hoạch. **[M]**
- **FR-046** Nút "Sinh lịch ngay bây giờ". **[M]**

### 3.6 Thông số vận hành
- **FR-050** Thông số gắn tài sản + ĐVT. "Cập nhật nhanh" thêm một dòng lịch sử, cập nhật giá trị cuối, giá trị trước và chênh lệch. **[T]**
- **FR-051** Hai màn hình biểu đồ theo thời gian; bộ lọc lưu sẵn theo cụm máy. **[M/D]**

### 3.7 Báo cáo và in
- **FR-060** Danh sách công việc: đã hoàn thành (M5), chưa hoàn thành (M3), mở rộng (M4). Lọc theo khoảng ngày, trạng thái, tài sản, người, loại bảo trì. Xuất Excel. **[T cho M4]**
- **FR-061** In phiếu thực hiện bảo trì (M1, PDF) và phiếu bảo dưỡng định kỳ kết hợp (M2, Excel). **[T cho M1]**
- **FR-062** Báo cáo tuổi thọ thiết bị. Site cũ trả lỗi 500 với dữ liệu thử. **[T]**
- Mẫu gốc: `discovery/site/report-templates/`.

### 3.8 Dùng chung
- **FR-070** Danh sách nào cũng có: tìm theo cột, bộ lọc, nhóm nhiều cấp, lưu bộ lọc, lọc khoảng ngày, xuất Excel, nhập CSV. **[M]**
- **FR-071** Trao đổi, người theo dõi và nhật ký thay đổi trên WO, WOR, tài sản. **[M]**
- **FR-072** Email thông báo WO/WOR bật/tắt trong Cấu hình chung (hiện **tắt**). **[D]**
- **FR-073** Trang chủ là bảng làm việc cá nhân, tự ghim các danh sách/biểu đồ. **[M]**
- **FR-074** Phân quyền: 6 vai trò bảo trì xếp cấp, 3 vai trò tài sản, cộng khoảng 20 quyền lẻ theo từng nút. **[M]**

### 3.9 Nhóm nghiệp vụ mở rộng (P4)
Mới khảo sát ở mức menu, workflow, phân quyền và cấu trúc view; **chưa chạy thử**. Phải đặc tả chi tiết từng nhóm trước khi làm.
- **FR-080** Mua hàng: yêu cầu mua, hỏi giá, đơn mua, duyệt hai cấp (ngưỡng 5.000 trong workflow), nhà cung cấp, bảng giá. **[M]**
- **FR-081** Kho: nhập, xuất, chuyển nội bộ, kiểm kho, tồn tối thiểu, phân tích xuất/nhập/tồn. **[M]**
- **FR-082** Nhập tồn kho từ file SAP và theo dõi quá trình nhập. **[M]** Đã có phần chỉ xem: nạp báo cáo "Subinventory Quantity Report" của Oracle ERP (`apps/inventory`).
- **FR-083** Bán hàng và CRM: đầu mối, cơ hội, báo giá (có bước duyệt), đơn hàng, cuộc gọi, khiếu nại. **[M]**
- **FR-084** Kế toán: hệ thống tài khoản Việt Nam, hóa đơn, thanh toán, bút toán, đối soát, kỳ/năm tài chính, thuế, tài sản khấu hao, báo cáo. **[M]**
- **FR-085** Bảo hiểm và tai nạn: hợp đồng, vụ việc (`draft → processing → done/cancel`), bồi thường, biên bản bàn giao hồ sơ. Admin không có quyền đọc phần lớn dữ liệu nhóm này. **[M]**
- **FR-086** Dự án/nhiệm vụ, khảo sát, IT helpdesk, cổng thông tin, nhắn tin nội bộ, lịch, SMS, thư viện tài liệu. **[M]**

## 4. Tiêu chí nghiệm thu
- **SC-001** 100% FR ưu tiên P1 đạt một trong ba mức: (1) khớp bằng chứng của site cũ; (2) khớp đặc tả khi không so được với site cũ; (3) người dùng ký chấp nhận. Mỗi FR ghi rõ mức và bằng chứng.
- **SC-002** Số bản ghi sau khi chuyển khớp 100% với phần đã xuất được từ tài khoản admin, theo từng loại dữ liệu; liên kết cha-con không đứt.
- **SC-003** Người dùng thuộc Site A không xem được dữ liệu Site B. Ngoại lệ (chốt 2026-12-23): đường dẫn đầy đủ (FR-011) vẫn hiện tên các cấp cha nằm trên gốc Site; không mở được các cấp cha đó.
- **SC-004** Phiếu in M1–M5 đủ mọi trường của mẫu gốc.

## 5. Giả định
- "Giống hệt" là giống tính năng và quy tắc nghiệp vụ, không bắt buộc giống từng điểm ảnh.
- Thứ tự làm: P1 → P2 → P3 → P4. P1 phải dùng được độc lập trước khi sang nhóm sau.
- Công cụ quản trị riêng của OpenERP (cài module, sửa view, workflow engine) không phải tính năng nghiệp vụ nên không dựng lại.

## 6. Quyết định và điểm còn mở

Quyết định ngày 23/12/2026:
- Q: Nền tảng? → Tự viết web app (không dùng Odoo). Django 5.2 LTS + HTMX + PostgreSQL 18 (ADR-001).
- Q: Phạm vi? → Làm tất cả, gồm cả P3 và P4. Mua hàng, kho, kế toán (FR-080, 081, 082, 084) để làm sau, chưa đưa vào kế hoạch đợt này.
- Q: Bản sao lưu PostgreSQL? → Không xin được; xuất phần tài khoản admin đang thấy, **chấp nhận thiếu** dữ liệu của Site chưa được gán. Chưa xuất, làm sau.
- Q: Quan hệ với Atlas CMMS ở `D:/projects/cmms`? → Web riêng, độc lập.
- Q: Dữ liệu ZZTEST? → Giữ nguyên, không thử thêm trên site cũ.

Còn mở:
1. [NEEDS CLARIFICATION: Web mới chạy trên máy chủ nào?]
2. [NEEDS CLARIFICATION: Khi tới P4, ai mô tả và nghiệm thu nghiệp vụ mua hàng, kho, kế toán, bảo hiểm? Không chặn P1–P3.]
