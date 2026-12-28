# Kiến trúc dự án

Đã có khung, đăng nhập (phase 1), phân quyền, Site, cây tài sản, danh mục (phase 2), khung danh sách và trao đổi (phase 3), form và quy trình phiếu (phase 4), màn hình tài sản (phase 5), yêu cầu sửa chữa (phase 6), thông số vận hành (phase 7), kế hoạch bảo trì và sinh phiếu (phase 8), báo cáo và bảng làm việc (phase 9), triển khai và vận hành (phase 10). Kế hoạch P1: `plans/261223-0939-workflow-init/plan.md`; mô hình dữ liệu: `data-model.md` cùng thư mục.

`Trình duyệt → Django 5.2 (HTMX) → PostgreSQL 18`, cộng một container chạy tác vụ nền 10 phút/lần. Triển khai bằng Docker Compose; trên máy chủ thật có thêm `nginx` đứng trước và `backup` (`compose.prod.yaml`, cách dùng ở `deployment-guide.md`).

## Cấu trúc mã

| Chỗ | Việc |
|---|---|
| `config/settings/` | `base`, `development`, `test`, `production`; bí mật chỉ lấy từ biến môi trường |
| `apps/core/` | layout, menu (`navigation.py`), `/healthz` |
| `apps/accounts/` | `User`, đăng nhập, khoá sau 5 lần sai (`lockout.py`), buộc đổi mật khẩu (`middleware.py`) |
| `apps/accounts/roles.py` | Bảng vai trò và quyền; `sync_roles` ghi vào DB, chạy sau mỗi lần `migrate` |
| `apps/core/crud/` | Màn hình danh mục khai báo bằng `CatalogDefinition` trong `catalog_definitions.py` của từng app |
| `apps/core/lists/` | Khung danh sách: khai `ListDefinition` trong `list_definitions.py` của app là có tìm, lọc, nhóm, các cách xem, bộ lọc đã lưu, Excel. `timeline.py`: biểu đồ đường theo thời gian, tối đa 8 đường, 5.000 điểm |
| `apps/core/lines/` | Bảng dòng con sửa tại chỗ (vật tư, chi phí, đối tác...): khai `LineSection`, dùng chung cho phiếu, tài sản, BOM |
| `apps/core/stale.py` | Lưu sau khi người khác vừa sửa: ô mình không đụng tới thì lấy dữ liệu mới |
| `apps/core/imports/` | Nhập CSV: xem trước, báo lỗi từng dòng, ghi tất cả hoặc không ghi gì |
| `apps/core/chatter/` | `{% chatter object %}`: bình luận, theo dõi, nhật ký, file đính kèm cho mọi đối tượng đã đăng ký |
| `apps/core/numbering.py` | Số chứng từ chạy tiếp, không trùng khi nhiều người cùng tạo |
| `apps/catalogs/` | Bảng danh mục |
| `apps/workorders/` | Phiếu công việc; định nghĩa "chưa xong, quá hạn" chỉ nằm ở `statuses.py`; tạo phiếu qua `services.py` |
| `apps/workorders/transition_table.py`, `transitions.py` | Bảng chuyển trạng thái và hàm `apply`; mọi đường đổi trạng thái đều qua đây |
| `apps/workorders/field_locks.py` | Trường nào khoá ở trạng thái nào; form, dòng con, file đính kèm cùng đọc bảng này |
| `apps/workorders/side_lists.py` | Phân tích công việc, phân tích vật tư, lịch sử dừng máy |
| `apps/repair_requests/` | Yêu cầu sửa chữa: `states.py` (trạng thái, khoá trường), `actions.py` (nút nào, ai bấm), `services.py` (sinh phiếu, đóng mở theo phiếu) |
| `apps/meters/` | Thông số vận hành và lần đọc. Mọi lần đọc mới đi qua `services.record_reading`; cuối hàm này xét luật thông số |
| `apps/planning/schedule.py` | Tính kỳ của luật thời gian, không đụng DB |
| `apps/planning/generation.py`, `triggers.py` | Sinh phiếu theo thời gian; theo thông số và sự kiện. Phiếu chỉ được dựng ở `builder.py`, kết quả ghi ở `journal.py` |
| `apps/planning/approval.py`, `services.py`, `edits.py` | Duyệt, xem trước; ghi kế hoạch và luật, thu hồi duyệt khi lịch đổi |
| `apps/planning/milestones.py`, `follow_ups.py` | Tính lại kỳ và mốc khi sửa luật, xong phiếu, sửa lần đọc. Duyệt lại không tính lại lịch |
| `apps/planning/scheduler.py` | Một lượt của container `scheduler` (lệnh `run_scheduler`) và cách web biết nó còn chạy |
| `apps/reports/` | Báo cáo: `definitions.py` khai cột và form lọc, `rows.py` lấy dòng, `workbook.py` ghi Excel; `periodic.py` là M2, `pdf.py` dựng M1 bằng WeasyPrint và chỉ đọc `static/` |
| `apps/core/dashboard.py` | Bảng làm việc: ô là `SavedFilter` được ghim. App khác thêm ô mặc định bằng `register_default_tile` |
| `apps/core/export_log.py` | `log_export`: mọi đường xuất file phải gọi trước khi gửi file |
| `apps/operations/` | Phần chỉ có ý nghĩa khi chạy thật: IP người dùng sau nginx, mã yêu cầu trong log, trang trạng thái, đọc kết quả sao lưu |
| `scripts/legacy_export/` | Đọc site cũ qua trình duyệt đã đăng nhập, ghi ra `export/`. Mọi lệnh đi qua danh sách chỉ đọc ở `rpc.py` |
| `apps/legacy/` | Nạp file xuất (`import_legacy`) và đối chiếu (`reconcile_legacy`). `tables_*.py` khai cột nào thành cột nào, `*_rules.py` tính cột không chép thẳng được. Xoá được sau khi chuyển hẳn |
| `docker/nginx/`, `docker/backup/` | Cấu hình nginx, trang bảo trì; script sao lưu, dọn bản cũ, phục hồi |
| `scripts/deploy.sh`, `rollback.sh`, `restore.sh`, `restore-test.sh` | Chạy trên máy chủ; phần chung ở `production.sh` |
| `apps/assets/` | `Asset`, `AssetCategory`, `Site`, `Project`; `scoping.py` lọc theo Site; `services.py` ghi cây |
| `apps/assets/relocation.py` | Đổi vị trí cả nhánh, ghi `LocationHistory`, gỡ dự án của Site cũ khỏi phiếu |
| `apps/assets/images.py` | Ảnh tài sản: vẽ lại để bỏ metadata, thu về 2.560 px, tạo ảnh nhỏ |
| `static/third_party/` | HTMX, Tabler, font. Đổi phiên bản trong `scripts/update_third_party.py` rồi chạy lại |

- Mọi trang mặc định cần đăng nhập; trang công khai phải ghi `@login_not_required`.
- Quyền có hai lớp, view phải qua cả hai: Django permission cho hành động, `visible_to(user)` cho dữ liệu. Không viết lọc Site riêng.
- Quyền xem danh mục cấp cho mọi vai trò để ô chọn chạy được. Màn hình danh mục hỏi `CatalogDefinition.opens_for`: có quyền thêm, sửa, hoặc là quản trị.
- Ô chọn bản ghi có phạm vi dùng `ScopedModelChoiceField`; trang chi tiết dùng `ScopedDetailMixin`.
- Ghi cây tài sản chỉ qua `services.py`: khoá cây → đọc lại nút → kiểm tra → ghi. Đổi tài sản cha chỉ qua `relocate`.
- Tên lưu sẵn (nhật ký, lịch sử vị trí) có thể thuộc Site khác sau khi tài sản đổi Site. Hiện ra phải che: `LocationHistory.visible_to`, `redact_log` của `WorkOrder`, `RepairRequest`, `Meter`.
- Mọi view có dữ liệu phải khai `scope`; mọi bảng mới phải phân loại trong `tests/scoping.py`. Quên thì test đỏ.
- Trạng thái danh sách nằm trọn trong URL; tham số lạ bị bỏ, giá trị sai thì bỏ và báo. Dữ liệu luôn bắt đầu từ `visible_to(người đang xem)`.
- Thay đổi trường ghi nhật ký bằng `record_changes` ở `services.py`, không dùng signal.
- Liên kết yêu cầu và phiếu chỉ lưu ở `WorkOrder.repair_request`. Phiếu vào hoặc rời 7, 8 thì gọi `sync_from_work_order`. Thứ tự khoá: cây tài sản, thông số (theo id), phiếu, kế hoạch, luật, yêu cầu, bộ đếm.
- Giá trị cuối của thông số là lần **nhập** sau cùng, không phải ngày đọc mới nhất. Nhiều thông số thì gọi `lock_meters` một lượt trước khi ghi.
- Phiếu chỉ tự sinh khi bật "Tự sinh phiếu từ kế hoạch" trong Cấu hình chung, kế hoạch đã duyệt và luật đang bật. Mọi đường ghi kế hoạch, luật đều qua `lock_plan`.
- Luật thông số hoặc sự kiện bị lỗi không làm mất lần đọc: ghi `GenerationLog` là `failed`, scheduler thử lại tối đa 5 lần rồi hiện cảnh báo ở trang chủ.
- Trang chủ báo "Bộ định thời đã ngừng" khi quá 25 phút không có lượt nào xong. `/healthz` không kiểm việc này.
- Phiếu vào 7, 8 hoặc bị xoá thì gọi `follow_ups.order_finished` để luật động tính kỳ kế tiếp. Xoá phiếu chỉ qua `workorders/removal.py`.
- `WorkOrder.is_backlog` đánh dấu phiếu tồn từ web cũ (KB-12): lệnh nạp và migration 0008 đặt, `transitions.apply` xoá. Chỉ bộ lọc sẵn ở `workorders/presets.py` và màu dòng đọc cột này; `unfinished()`, báo cáo và sinh phiếu thì không.
- Trường bị khoá thì bị bỏ khỏi form ở máy chủ, nên giá trị gửi lên cho nó không được đọc.
- Lưu form và chuyển trạng thái nằm trong một transaction, trên bản phiếu đang giữ khoá. Form mang `updated_at` để phát hiện người khác vừa sửa.
- Email của phiếu gửi sau khi commit; gửi lỗi chỉ ghi log. Cần `EMAIL_HOST` và bật trong Cấu hình chung.
- 12 quyền quy trình `accounts.wo_*` được cấp riêng cho từng người, không đi theo vai trò.
- File đính kèm nằm ở volume `media`, chỉ tải được qua view có kiểm quyền; view gửi file bằng `core.files.send_file`. Có nginx thì hàm này trả `X-Accel-Redirect` để nginx đọc file.
- Thêm `FileField` mới thì thêm một dòng vào `docker/backup/referenced-files.sql`, để phục hồi thử kiểm cả file đó. Quên thì test đỏ.
- `X-Real-IP` chỉ được tin khi `BEHIND_PROXY` bật, và chỉ `compose.prod.yaml` bật nó vì ở đó `web` không mở cổng.
- Log không được chứa mật khẩu, nội dung form, từ khoá tìm kiếm: nginx bỏ phần sau dấu `?`, PostgreSQL không ghi câu lệnh lỗi, `SafeFormatter` bỏ đoạn DETAIL.
- Migration phải để bản mã liền trước vẫn chạy được (thêm cột thì cho trống hoặc có mặc định, xoá cột thì để bản sau): `rollback.sh` lùi image nhưng giữ DB.
- Image có ba nhãn: `runtime` đang chạy, `good` là bản cập nhật xong gần nhất, `previous` là bản trước đó.
- CSP cấm script và style nội tuyến, cấm nguồn ngoài.
- Ứng dụng dùng tài khoản PostgreSQL riêng, không phải superuser.
- FullCalendar 7.2.0 đã thử bằng thẻ script dưới CSP này: chạy được (`all/global.js` + theme classic + locale `vi`). Cần trình duyệt có `Temporal`; thiếu thì trang lịch báo và mời xem dạng Danh sách.

## Chạy và kiểm tra

```bash
cp .env.example .env        # rồi điền các giá trị trống
docker compose up -d        # http://localhost:8000
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed_demo   # 3.600 tài sản, thông số, kế hoạch, 5.000 phiếu mẫu, in mật khẩu ra màn hình
bash scripts/check.sh       # ruff, mypy, migration, pip-audit, gitleaks, pytest
docker compose --profile e2e run --rm e2e pytest -m e2e   # trình duyệt thật
```

## Quyết định

### ADR-001: Dùng Django + PostgreSQL cho web CMMS mới

- **Status:** accepted, 2026-12-23, confidence low (bỏ qua spike)
- **Quyết định:** Python 3.13, Django 5.2 LTS, HTMX, PostgreSQL 18, Docker Compose, uv.
- **Giao diện (bổ sung 2026-12-23):** Tabler (Bootstrap 5), file tĩnh chép vào dự án, không build Node. Xem `docs/design-guidelines.md`.
- **Lý do:** có sẵn khung phân quyền, form, quản trị; một ngôn ngữ cho một người làm.
- **Mở lại khi:** HTMX không đáp ứng được danh sách phiếu công việc; hoặc các ngưỡng khác trong ADR.
- **Đầy đủ:** `plans/261223-0939-workflow-init/stack/ADR-001-django-web-app.md`
