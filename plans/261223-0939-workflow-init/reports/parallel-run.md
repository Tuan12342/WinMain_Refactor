# Nghiệm thu P1: web mới so với site cũ

Ngày 2026-12-25. **Trạng thái: người dùng đã ký ngày 2026-12-25.**

File này được commit nên chỉ có mã, số lượng và id. Dữ liệu thật nằm ở `export/`, ngoài git.

## 1. Chuyển dữ liệu (SC-002)

Lượt xuất đầy đủ 2026-12-25, nạp vào DB riêng, chưa phải DB production.

| Kiểm | Kết quả |
|---|---|
| Số lượng trên site cũ trước và sau khi xuất | Không đổi ở mọi bảng |
| `reconcile_legacy` | 190/190 mục khớp, sau hai lần nạp liên tiếp |
| Tài sản / phiếu / yêu cầu / kế hoạch | 3.573 / 2.999 / 84 / 579 |
| Luật thời gian / luật thông số / thông số | 246 / 730 / 794 |
| Vật tư / người dùng / nhân viên / Site | 26.354 / 141 / 140 / 19 |
| Phiếu ở trạng thái 9 | 504, giữ nguyên |
| Bộ đếm phiếu | 5151; phiếu mới đầu tiên là 5152 |

Không nạp: bản ghi thử; 158 dòng đối tác và 14 dòng chi phí không có bản ghi cha; 2.595 tin nhắn, 1.297 người theo dõi có bản ghi cha không đọc được; 1 file video (tài liệu id 66); 19 tài liệu không gắn với gì.

Đã chốt với người dùng 2026-12-25: 25 luật thông số nạp ở trạng thái tắt; 30 dự án thành dự án dùng chung; 230/231 luật thời gian đang bật và đã duyệt thì đã hết hạn, nạp nguyên trạng để người phụ trách gia hạn.

## 2. Tốc độ với dữ liệu thật (ADR-001, điều kiện 3)

gunicorn 2 tiến trình, 10 người cùng lúc trong 45 giây, 728 lượt, không lỗi. Đo trên máy phát triển, gọi thẳng web, không qua nginx.

| Trang | Trung vị (s) | p95 (s) |
|---|---:|---:|
| Danh sách phiếu | 0,89 | 1,46 |
| Form phiếu | 0,87 | 1,62 |
| Danh sách tài sản | 0,67 | 1,24 |
| Cây tài sản | 0,20 | 0,64 |
| Mọi trang | 0,63 | 1,26 |

Đạt: p95 dưới 2 giây ở mọi trang. Cần đo lại trên máy chủ thật.

## 3. Từng yêu cầu (SC-001)

Mức 1: khớp bằng chứng đã thử trên site cũ. Mức 2: khớp đặc tả, vì không được ghi lên site cũ để so. Mức 3: cố ý khác site cũ, người dùng ký chấp nhận. Mã KB ở `reference-rules.md` mục 5. Cột bằng chứng theo nhãn của `project-spec.md`; cột test đếm chỗ đánh dấu FR trong `tests/`, cả bộ 1.684 test đạt, thêm 79 test trình duyệt đạt và 1 bỏ qua.

Đã ký: 11 yêu cầu mức 1, 18 mức 2, 12 mức 3.

| FR | Bằng chứng site cũ | Mức | Khác biệt | Test | Người dùng ký |
|---|---|:-:|---|---|---|
| FR-001 | T | 3 | KB-03 (đã ký) | 41 (assets, core, meters, planning, repair_requests, reports, workorders) | 2026-12-25 |
| FR-002 | M | 2 |  | 1 (assets) | 2026-12-25 |
| FR-010 | T | 1 |  | 7 (assets, catalogs) | 2026-12-25 |
| FR-011 | T | 1 |  | 3 (assets) | 2026-12-25 |
| FR-012 | M | 2 |  | 6 (assets) | 2026-12-25 |
| FR-013 | T | 1 |  | 2 (assets) | 2026-12-25 |
| FR-014 | M | 2 |  | 6 (assets) | 2026-12-25 |
| FR-015 | M | 2 |  | 10 (assets, catalogs, repair_requests) | 2026-12-25 |
| FR-016 | D | 2 |  | 2 (assets, catalogs) | 2026-12-25 |
| FR-020 | T/M | 1 |  | 6 (repair_requests) | 2026-12-25 |
| FR-021 | M | 2 |  | 2 (repair_requests) | 2026-12-25 |
| FR-022 | M | 2 |  | 3 (repair_requests) | 2026-12-25 |
| FR-023 | T | 1 |  | 6 (repair_requests, workorders) | 2026-12-25 |
| FR-024 | T | 1 |  | 5 (repair_requests, workorders) | 2026-12-25 |
| FR-030 | T/D | 1 |  | 6 (assets, workorders) | 2026-12-25 |
| FR-031 | bảng trạng thái | 2 |  | 3 (catalogs, workorders) | 2026-12-25 |
| FR-032 | T | 3 | KB-01 (đã chốt) | 3 (e2e, workorders) | 2026-12-25 |
| FR-033 | M | 2 |  | 3 (workorders) | 2026-12-25 |
| FR-034 | T | 3 | KB-01 (đã chốt) | 1 (workorders) | 2026-12-25 |
| FR-035 | T | 1 |  | 3 (e2e, workorders) | 2026-12-25 |
| FR-036 | T | 3 | KB-02 (đã chốt) | 5 (workorders) | 2026-12-25 |
| FR-037 | M | 2 |  | 2 (e2e, workorders) | 2026-12-25 |
| FR-038 | T | 1 |  | 1 (workorders) | 2026-12-25 |
| FR-039 | M | 3 | KB-07 (đã chốt) | 7 (e2e, workorders) | 2026-12-25 |
| FR-040 | T | 3 | KB-08 (đã chốt) | 8 (e2e, planning) | 2026-12-25 |
| FR-041 | M | 2 |  | 4 (planning) | 2026-12-25 |
| FR-042 | D | 2 |  | 3 (planning) | 2026-12-25 |
| FR-043 | D | 3 | KB-04 (đã ký) | 4 (e2e, planning) | 2026-12-25 |
| FR-044 | M | 2 |  | 2 (planning) | 2026-12-25 |
| FR-045 | M | 3 | KB-05 (đã ký) | 3 (e2e, planning) | 2026-12-25 |
| FR-046 | M | 2 |  | 1 (planning) | 2026-12-25 |
| FR-050 | T | 1 |  | 7 (meters) | 2026-12-25 |
| FR-051 | M/D | 3 | KB-09 (đã ký) | 3 (e2e, meters, planning) | 2026-12-25 |
| FR-060 | T cho M4 | 3 | KB-07, KB-10 (đã chốt) | 3 (e2e, reports) | 2026-12-25 |
| FR-061 | T cho M1 | 1 |  | 2 (e2e, reports) | 2026-12-25 |
| FR-062 | T | 3 | KB-11 (đã chốt) | 1 (reports) | 2026-12-25 |
| FR-070 | M | 2 |  | 9 (core, repair_requests, workorders) | 2026-12-25 |
| FR-071 | M | 2 |  | 4 (core, repair_requests, workorders) | 2026-12-25 |
| FR-072 | D | 2 |  | 2 (repair_requests, workorders) | 2026-12-25 |
| FR-073 | M | 2 |  | 2 (core, e2e) | 2026-12-25 |
| FR-074 | M | 3 | KB-03, KB-06 (đã ký) | 4 (accounts, repair_requests) | 2026-12-25 |

## 4. Còn phải làm

- [x] So bằng mắt 20 bản ghi ở hai site: người dùng báo khớp hết, 2026-12-25. Gồm 6 phiếu, 2 yêu cầu, 3 luật thời gian, 3 luật thông số, 2 kế hoạch, 3 tài sản, 1 thông số.
- [x] Người dùng ký các khác biệt: KB-03, KB-04, KB-05, KB-09. Đã ký 2026-12-25.
- [x] Người dùng ký bảng ở mục 3. Đã ký 2026-12-25.
- [ ] Ngày chuyển hẳn: xuất lại sau khi mọi người ngừng nhập ở site cũ, rồi nạp vào DB production trống.
