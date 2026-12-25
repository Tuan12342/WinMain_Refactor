---
spec_id: phase-11-legacy-data-migration
status: completed
claimed_at: "2026-12-25T02:00:00Z"
tags: [database, critical]
acceptance_criteria:
  - "SC-002: số bản ghi từng loại khớp 100% với phần xuất được; liên kết cha-con không đứt"
  - "Site cũ không phát sinh thay đổi nào do việc xuất"
  - "SC-001: mỗi FR P1 đạt một trong ba mức nghiệm thu, đã ghi bằng chứng"
---

# Phase 11: Chuyển dữ liệu cũ và nghiệm thu

## Overview
Xuất phần tài khoản admin đang thấy, nạp vào web mới, đối chiếu, rồi nghiệm thu P1. **Chặn bởi:** người dùng đăng nhập site cũ trong trình duyệt.

## Requirements
- Chỉ đọc. Mọi lệnh đi qua danh sách cho phép: `search`, `search_count`, `read`, `fields_get`, `name_get`, và `perm_read` để lấy ngày tạo, người tạo (người dùng duyệt thêm 2026-12-25). Cấm `default_get` (từng làm nhảy bộ đếm phiếu), `create`, `write`, `unlink`, `copy`, `onchange_*`, nút, wizard, `report`, `export_data`.
- Không xin và không lưu mật khẩu admin; dùng phiên người dùng đã đăng nhập, như khi khảo sát (`discovery/site/tools/rpc-lib.js`).
- **Không gán thêm Site cho admin**: đó là ghi vào site cũ. Phần thiếu đã được chấp nhận.
- Dữ liệu xuất nằm ngoài git, có thông tin cá nhân nên xoá sau nghiệm thu.
- Kho git là công khai: `import-issues.csv`, báo cáo của `reconcile_legacy` và mọi file có dữ liệu thật chỉ ghi vào `/export/` (đã có trong `.gitignore`). `reports/parallel-run.md` được commit nên chỉ ghi mã FR, số lượng, id; không ghi tên người hay nội dung bản ghi.

## Architecture
`site cũ → export/*.jsonl + manifest.json → lệnh import_legacy → DB → lệnh reconcile_legacy → báo cáo`
- Xuất theo `id > cuối`, 200 bản ghi mỗi lần, `active_test: false`; ảnh, file tải riêng từng cái. `manifest.json` ghi số lượng, id nhỏ nhất, lớn nhất, giờ xuất. Đứt giữa chừng thì chạy tiếp.
- Nạp theo thứ tự: danh mục → phòng ban, chức vụ, nhân viên, người dùng → tài sản (cha trước con) → Site, dự án → vật tư → công việc, nhóm → thông số, lần đọc → kế hoạch, luật → sự kiện → yêu cầu → phiếu + dòng con → lịch sử, trao đổi, file.
- Lần đọc và sự kiện cũ ghi thẳng, **không** gọi `record_reading` hay luật. `generation_enabled` tắt suốt quá trình.
- `import_legacy` từ chối chạy khi DB có phiếu không mang `legacy_id`, để không ghi đè dữ liệu người dùng nhập.
- **Hai DB tách riêng:** nghiệm thu trên DB thử; ngày chuyển hẳn nạp vào DB production trống.
- Trạng thái, loại bảo trì ánh xạ theo `id`, không theo `system_code`.
- Khoá theo `legacy_id`: chạy lại thì cập nhật, không nhân đôi. Toàn bộ chạy trong transaction, có chế độ `--dry-run`.
- `User`, `Comment`, `ChangeLog`, `Attachment` chưa có `legacy_id` (không kế thừa `AuditedModel`): thêm bằng migration, cùng kiểu số nguyên, duy nhất, cho phép trống. Riêng `ChangeLog` duy nhất theo cặp (`legacy_id`, `label`), vì một tin nhắn cũ có thể ghi nhiều trường đổi. `Follower` không cần, khoá theo ràng buộc `follower_unique` sẵn có.
- `created_at`, `updated_at` của `AuditedModel` tự lấy giờ hiện tại khi lưu: sau khi lưu, ghi lại giờ gốc của site cũ (`create_date`, `write_date`) bằng `QuerySet.update()`. Chạy lại cũng phải giữ giờ gốc.
- Ba gốc `AssetCategory` do migration tạo sẵn chưa có `legacy_id`: khớp theo `sys_code` 1/2/3 rồi gán `legacy_id`, không tạo gốc mới. Các danh mục tạo sẵn khác đã có `legacy_id`.
- Bỏ qua các bản ghi ZZTEST theo danh sách id trong báo cáo khảo sát, liệt kê riêng khi đối chiếu.

## Implementation Steps
1. Script xuất có danh sách lệnh cho phép + test chứng minh lệnh ngoài danh sách bị chặn. Ghi số lượng các bảng chính trước và sau khi xuất để chứng minh không đổi.
2. Chạy thử trên 50 bản ghi mỗi loại và toàn bộ luật thông số, soát tay, rồi xuất toàn bộ.
3. Migration thêm `legacy_id` cho bốn bảng ở mục Architecture, rồi viết `import_legacy`: giờ của OpenERP lưu UTC → chuyển đúng múi giờ; `False` → trống; −1 → trống ở luật.
4. Dữ liệu bẩn, không âm thầm sửa, ghi vào `import-issues.csv`:
   - Ngày kết thúc trước ngày bắt đầu: ràng buộc DB chặn → để trống ngày kết thúc, lưu giá trị gốc vào ghi chú nhật ký.
   - Mã phiếu trống hoặc trùng: giữ phiếu, bản sau thêm hậu tố `-2`, mã trống thành `LEGACY-<id>`.
   - Hai phiếu cùng luật cùng hạn: giữ cả hai, bỏ liên kết luật ở bản sau, vẫn giữ kế hoạch.
   - Danh mục trùng tên (giữ nguyên, người dùng gộp sau); tài sản có cha không đọc được (đưa vào nhánh "Chưa xác định vị trí").
   - Luật thông số dò theo (tài sản, ĐVT), còn nhiều kết quả thì so tên luật với tên thông số (ví dụ "Độ rung ngang", "Độ rung đứng" của cùng một ổ). Vẫn không rõ hoặc luật tần số 0: nạp ở trạng thái tắt, liệt kê để người dùng chọn thông số. Đếm số luật này ngay ở bước 2 và **người dùng duyệt danh sách trước khi chuyển hẳn**. Lượt thử 2026-12-25: 25/730 luật nạp ở trạng thái tắt, người dùng đã đồng ý.
5. Người dùng: mật khẩu không dùng được + `must_change_password`; ánh xạ vai trò và quyền lẻ theo id nhóm trong `reference-rules.md`. Quản trị cấp mật khẩu tạm từng người.
6. Bộ đếm phiếu đặt bằng số lớn nhất của 5 chữ số cuối, tối thiểu 5151.
7. **Kế hoạch nạp ở trạng thái đã duyệt như cũ, nhưng `generation_enabled` tắt** (chặn cả luật thông số và sự kiện) cho tới khi người dùng xem danh sách phiếu sắp sinh (`run_scheduler --once --dry-run`) cùng danh sách luật thông số đang bật, và đồng ý.
8. `reconcile_legacy`: so số lượng từng loại, từng trạng thái phiếu, tổng chi phí, số con của từng tài sản, **số liên kết khác trống của từng khoá ngoại**, 50 bản ghi ngẫu nhiên từng trường.
9. Đo lại p95 với dữ liệu thật (điều kiện 3 ADR-001).
10. Nghiệm thu: `reports/parallel-run.md`, mỗi FR một dòng, ghi mức nghiệm thu: (1) khớp bằng chứng site cũ, (2) khớp đặc tả khi không so được, (3) người dùng ký chấp nhận. Khác biệt trỏ về mã KB. Không thao tác ghi trên site cũ; so với bằng chứng đã có và phần đọc được.
11. Ngày chuyển hẳn: người dùng ngừng nhập trên site cũ → xuất lần cuối → nạp vào DB production **trống** → đối chiếu → mở cho người dùng → bật `generation_enabled`. Dữ liệu nhập thử khi nghiệm thu không mang sang.

## Success Criteria
- [x] `test_extractor_blocks_write_methods`; số lượng trên site cũ trước và sau khi xuất bằng nhau.
- [x] Đối chiếu khớp 100%; mốc khảo sát 23/12/2026 để so sơ bộ: 3.573 tài sản, 2.999 phiếu, 84 yêu cầu, 579 kế hoạch, 246 luật thời gian, 730 luật thông số, 794 thông số, 2.372 lần đọc, 26.354 vật tư, 141 người dùng, 140 nhân viên, 19 Site.
- [x] Chạy nạp hai lần, số lượng không đổi.
- [x] `test_import_refuses_when_native_work_orders_exist`, `test_import_does_not_trigger_rules`.
- [x] `test_import_keeps_legacy_timestamps`, `test_import_reuses_seeded_category_roots`, `test_import_twice_keeps_users_and_chatter_counts`.
- [x] `git status` không hiện file nào có dữ liệu thật sau khi xuất, nạp, đối chiếu.
- [x] 504 phiếu "Chờ duyệt đóng" vẫn là trạng thái 9 sau khi nạp.
- [x] Phiếu mới đầu tiên có số lớn hơn mọi phiếu cũ.
- [x] Người dùng ký nhận báo cáo đối chiếu và chạy song song.

## Risk Assessment
- Thiếu dữ liệu Site admin không thuộc: đã chấp nhận; báo cáo ghi rõ số liên kết trỏ tới bản ghi không đọc được.
- Đọc nhiều làm site cũ chậm: nghỉ giữa các lần đọc, chạy ngoài giờ.
- Chỉ xuất dữ liệu từ trong mạng công ty hoặc qua VPN.
- Một số FR không chạy song song được vì không được ghi thêm lên site cũ: dùng mức 2 hoặc 3, không ghi là "khớp site cũ".
