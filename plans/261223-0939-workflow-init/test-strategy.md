# Chiến lược kiểm thử: P1 Web CMMS

## Coverage Map

| # | Tiêu chí (nguyên văn) | Mức | Đạt khi | Phase |
|---|---|---|---|---|
| SC-001 | 100% FR ưu tiên P1 đạt một trong ba mức: (1) khớp bằng chứng của site cũ; (2) khớp đặc tả khi không so được với site cũ; (3) người dùng ký chấp nhận. Mỗi FR ghi rõ mức và bằng chứng. | integration + manual | Mỗi FR có dòng trong `parallel-run.md` kèm mức; khác biệt trỏ về mã KB | 2–9, chốt ở 11 |
| SC-002 | Số bản ghi sau khi chuyển khớp 100% với phần đã xuất được từ tài khoản admin, theo từng loại dữ liệu; liên kết cha-con không đứt. | integration | `reconcile_legacy` thoát mã 0, 0 dòng lệch | 11 |
| SC-003 | Người dùng thuộc Site A không xem được dữ liệu Site B. | integration | Test quét mọi URL, lookup, xuất file, file đính kèm: 404 hoặc không có dòng Site B; POST id Site B bị từ chối | 2, chạy lại mọi phase |
| SC-004 | Phiếu in M1–M5 đủ mọi trường của mẫu gốc. | integration + manual | Danh sách đối chiếu không còn ô trống; người dùng xem bản in | 9 |

## Mức kiểm thử
- **Unit** (không DB): bảng chuyển trạng thái, khoá trường, tính kỳ, năm.tháng.
- **Integration**: PostgreSQL 18 thật. Tranh chấp dùng `TransactionTestCase` với hai kết nối. Không giả lập DB; chỉ thay đồng hồ và SMTP.
- **E2E** (Playwright, trong Docker): đăng nhập; yêu cầu → phiếu → đóng; nhập thông số → sinh phiếu; kế hoạch → bộ định thời `--once` → phiếu; xuất M4. Chạy ở 1366px và 375px, kèm axe.
- **Manual**: hình thức bản in (cần mắt người), nghiệm thu với người dùng thật.

Test đặt tên theo hành vi và gắn `@pytest.mark.fr("FR-031")`; `scripts/fr-coverage.py` báo FR P1 nào chưa có test.

## Not Covered

| Phần | Vì sao | Rủi ro chấp nhận |
|---|---|---|
| Sinh phiếu sau khi duyệt trên site cũ (FR-040 chiều thuận) | Không được thử thêm trên site cũ | Chỉ so với phiếu cũ đã sinh |
| Luật sự kiện, luật "mỗi N đơn vị" so với site cũ | Site cũ không có dữ liệu chạy thật | Đúng theo đặc tả, có thể khác site cũ |
| Phân công lại phiếu, trạng thái 16 | Admin thiếu nút khi khảo sát | Kết quả là giả định ⚠️ |
| Cách lọc ngày của M2, M3, M5 | Chưa chạy trên site cũ | Người dùng xác nhận khi nghiệm thu |
| Gửi email thật | Đang tắt, chưa có SMTP | Thử khi bật |

## Regression Risk
Mã mới hoàn toàn. Chỗ dễ vỡ nhất: `transitions.apply` (phase 6, 8 nối vào), `visible_to` (mọi màn hình), `record_reading` (phase 8 nối vào). Cả ba có test riêng từ lúc tạo. Test tranh chấp kiểm thứ tự khoá ở phase 4.

## Data & Environment
`seed_demo` + factory; không dùng dữ liệu thật trong test. Secret test sinh tự động, không commit.

## Running
Chạy song song các phần độc lập:
```bash
docker compose run --rm web pytest -n auto -m "not e2e"
docker compose run --rm e2e pytest -m e2e
bash scripts/check.sh
```
Thứ tự mỗi phase: `/test` → `/quality` → `/code-review`.
