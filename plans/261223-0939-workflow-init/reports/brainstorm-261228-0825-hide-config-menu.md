# Ẩn mục Cấu hình với người dùng thường

Ngày: 2026-12-28. Trạng thái: người dùng đã chốt hướng, chưa làm.

## Vấn đề

Menu hiện mục theo quyền **xem** (`apps/core/navigation.py`). Quyền xem nhân viên, danh mục cấp cho mọi vai trò (`EVERYONE` trong `apps/accounts/roles.py`), quyền xem Site cấp cho mọi vai trò tài sản. Hầu hết 141 tài khoản vì thế thấy Cấu hình dù không sửa được gì.

## Quyết định (người dùng chốt 2026-12-28)

1. Quản trị hệ thống thấy đủ Cấu hình. Quản lý bảo trì chỉ thấy **Cấu hình chung**. Người khác không thấy mục Cấu hình.
2. Chặn cả địa chỉ gõ thẳng, không chỉ ẩn menu.
3. Người đang sửa được danh mục vẫn sửa được, vào từ menu khác:
   - **Bảo trì** → Hướng dẫn công việc, Nhóm công việc: ai có quyền lẻ `task_create` (117 tài khoản đang dùng).
   - **Tài sản** → Danh mục tài sản: Quản lý bảo trì, Nhân viên và Quản lý tài sản, Quản trị.

## Cách làm

**Không đổi quyền trong `roles.py`.** `LookupView` kiểm `accounts.view_employee`, `accounts.view_department`; thu hồi quyền xem là hỏng ô chọn trong phiếu và yêu cầu sửa chữa.

| Chỗ | Đổi |
|---|---|
| `apps/core/navigation.py` | Nhân viên → `accounts.change_employee`; Site → `assets.change_site`; Danh mục → `accounts.change_user` (đã dùng cho Trạng thái hệ thống). Thêm 3 mục ở Bảo trì, Tài sản theo quyền `change` |
| `apps/core/crud/definition.py` | Thêm luật "được mở màn hình": có quyền thêm hoặc sửa danh mục đó, hoặc là quản trị (cần cho Trạng thái phiếu, Loại bảo trì: không ai sửa được) |
| `apps/core/crud/views.py` | `CatalogListView` dùng luật trên. `CatalogIndexView` chỉ cho quản trị. Nút quay lại không trỏ về trang mà người xem không vào được |
| `apps/assets/views.py` | `SiteListView` cần `assets.change_site` |
| Tài liệu | `reference-rules.md` mục 1 (tách "xem trong ô chọn" và "mở màn hình"), `user-guide.md` (đường vào hướng dẫn, danh mục tài sản) |

## Phương án đã loại

- Thu hồi quyền xem: hỏng ô chọn trong form.
- Chỉ ẩn menu: ai lưu địa chỉ vẫn xem được.
- Giữ Danh mục cho người có `task_create`: khoảng 117 người vẫn thấy Cấu hình.

## Tiêu chí nghiệm thu

- **SC-1** Với mỗi vai trò không phải Quản trị và Quản lý bảo trì, kể cả khi có `task_create`: trang chủ không có mục Cấu hình.
- **SC-2** Quản lý bảo trì chỉ thấy Cấu hình chung trong mục này. Quản trị thấy đủ như hiện nay.
- **SC-3** Các vai trò ở SC-1 mở `/catalogs/`, `/catalogs/employees/`, `/assets/sites/` nhận 403.
- **SC-4** Người có `task_create` mở, thêm, sửa, xoá hướng dẫn và nhóm công việc từ menu Bảo trì; nhân viên tài sản mở được Danh mục tài sản từ menu Tài sản.
- **SC-5** Khách bảo trì vẫn tìm được nhân viên trong ô chọn (`/lookup/employees/`, `/lookup/active-employees/`).

## Rủi ro

| Rủi ro | Mức | Xử lý |
|---|---|---|
| Người chỉ xem không còn tra được danh mục Vật tư, BOM, Đối tác, Nhân viên, Site | Vừa | Hệ quả của quyết định 2. Báo trước cho người dùng; ai thật sự cần thì mở riêng từng danh mục |
| Test cũ khẳng định khách xem được danh mục | Chắc chắn | Đổi `test_viewer_sees_no_edit_controls` theo luật mới; soát `test_sites.py`, `test_asset_access.py`. Không xoá phần kiểm thêm, sửa, xoá bị 403 |
| Lưu địa chỉ cũ của trang danh mục | Thấp | Người có quyền sửa vẫn mở được đúng địa chỉ đó |

Cỡ việc: nhỏ. Không đổi dữ liệu, không migration, không cần `sync_roles`.

## Câu hỏi còn mở

Không có.
