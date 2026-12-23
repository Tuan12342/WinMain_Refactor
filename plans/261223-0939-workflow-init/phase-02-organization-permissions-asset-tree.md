---
spec_id: phase-02-organization-permissions-asset-tree
status: completed
claimed_at: ""
docs_synced_at: "2026-12-23"
tags: [backend, database, auth]
acceptance_criteria:
  - "✅ FR-001: người dùng chỉ thấy tài sản thuộc cây của Site được gán; không có Site thì không thấy gì"
  - "✅ FR-002, FR-010, FR-011, FR-074 có test đạt"
  - "✅ SC-003: test cách ly Site dùng chung đã có và áp cho mọi model có tài sản"
---

# Phase 2: Tổ chức, quyền, cây tài sản, Site

## Overview
Lớp nền cho mọi màn hình sau: ai được làm gì, và được thấy dữ liệu nào.

## Requirements
- Bảng theo `data-model.md`: accounts, catalogs, `Asset`, `AssetCategory`, `Site`, `Project` và danh mục tài sản.
- Vai trò và 17 quyền lẻ theo `reference-rules.md` mục 1.
- FR-002: Site hệ thống "No Site" không sửa được tên và gốc; không có thao tác xoá Site.

## Architecture
Ba hàm mà mọi phase sau phải dùng, không viết lọc Site riêng:

```python
# apps/assets/scoping.py
def visible_assets(user: User) -> QuerySet[Asset]
class SiteScopedQuerySet(QuerySet):          # asset_path = "asset" mặc định
    def visible_to(self, user: User) -> Self
# apps/assets/services.py
def create_asset(*, parent: Asset | None, by: User, **fields) -> Asset
def rename_asset(asset: Asset, name: str, *, by: User) -> None
```
- `visible_to`: OR các điều kiện `path__startswith` của gốc Site; **không có gốc nào thì `.none()`**. Quyền `view_all_sites` (chỉ Quản trị) bỏ qua lọc (KB-03).
- Gốc Site để trống thì Site đó không cho thêm quyền xem gì.
- **Dữ liệu gửi lên cũng phải lọc**: mọi khoá ngoại và M2M nhận từ form hoặc CSV lấy từ queryset `visible_to(user)`. Lọc ô chọn là chưa đủ, vì người dùng sửa được thân request. Dùng chung `ScopedModelChoiceField`.
- **Quan hệ phụ cũng phải lọc**: `related_assets` hiện qua `visible_assets(user)`, phần còn lại ghi "n tài sản ngoài phạm vi". Áp dụng cho form, Excel, bản in, nhật ký thay đổi.
- **Ghi cây**: lấy khoá advisory → đọc lại các nút từ DB → kiểm tra → ghi. Treebeard dùng `path` trong bộ nhớ, đọc trước khoá là có thể ghi nhầm nhánh.
- Quyền chia làm hai lớp: Django permission cho hành động, `visible_to` cho dữ liệu. View phải qua cả hai.
- Vai trò lưu bằng Django Group. Vai trò cha chứa sẵn toàn bộ quyền của vai trò con, dựng bằng lệnh `sync_roles` (chạy lại được).

## Implementation Steps
1. Model và migration accounts, catalogs, assets. Bật `pg_trgm`, `unaccent` bằng migration; chỉ mục trigram trên tên, mã tài sản.
2. Data migration tạo danh mục cố định: 15 trạng thái phiếu và 3 loại bảo trì (`code` = id site cũ), 3 gốc danh mục tài sản (sys_code 1, 2, 3), 4 trạng thái tài sản (FR-016), mức A/B/C, Site "No Site". Tên lấy từ `discovery/site/raw/`.
3. `apps/accounts/roles.py` khai báo bảng vai trò, quyền; lệnh `sync_roles`.
4. Dịch vụ cây tài sản: tạo, đổi tên; cập nhật `full_name` cả nhánh; khoá cây bằng `pg_advisory_xact_lock` khi ghi.
5. `visible_assets`, `SiteScopedQuerySet`, cộng `ScopedDetailMixin` (đối tượng ngoài phạm vi trả 404).
6. Màn hình quản trị: người dùng (gán vai trò, quyền lẻ, Site, đặt lại mật khẩu), nhân viên, phòng ban, chức vụ, Site, danh mục. Một bộ view CRUD khai báo cho danh mục, không viết riêng từng cái.
7. Lệnh `seed_demo`: 3.600 tài sản sâu 9 cấp, 3 Site, 30 người dùng đủ vai trò. Chỉ chạy khi `DEBUG`.
8. Test cách ly dùng chung `tests/scoping.py`: nhận model hoặc URL, khẳng định người Site A không thấy bản ghi Site B, và POST id của Site B vào từng trường quan hệ đều bị từ chối.

## Success Criteria
- [x] `test_user_without_site_sees_nothing`, `test_two_sites_union`, `test_prefix_sibling_not_leaked` (đường dẫn `0001` không lẫn `00010`).
- [x] `test_role_matrix`: mọi ô của bảng quyền trong `reference-rules.md`.
- [x] `test_rename_updates_descendants`: đổi tên gốc, `full_name` cả nhánh đúng.
- [x] `test_no_site_is_immutable`, `test_site_cannot_be_deleted`.
- [x] `test_status_codes_equal_legacy_ids`: đủ 15 mã 1–4, 6–16, tên khớp `screens.json`.
- [x] `test_concurrent_tree_writes`: hai kết nối, sau đó `Asset.find_problems()` rỗng.
- [x] Lọc Site trên 3.600 tài sản dùng chỉ mục (kiểm bằng `EXPLAIN`).

## Risk Assessment
- Quên lọc Site ở một view là lộ dữ liệu: test quét mọi URL có tham số id, URL nào chưa khai báo phạm vi thì test đỏ.
- Hai người sửa cây cùng lúc: khoá advisory, test với hai kết nối.
- `sync_roles` ghi đè quyền chỉnh tay: chỉ quản lý các nhóm vai trò; quyền lẻ gán thẳng cho người dùng không bị đụng.

## Kết quả (2026-12-23)
- 215 test thường, 8 test trình duyệt (1366 và 375, có axe) đạt; `scripts/check.sh` đạt 8/8. Review 8,0/10, 0 lỗi nghiêm trọng, đã sửa các lỗi có thật.
- Bẫy cho phase sau ghi ở mục "Nối từ phase 2" của phase 3, 4, 5, 10.
- Chưa có màn hình nhập `Project`: chưa phase nào nhận, cần chốt trước phase 4.
- Chấp nhận: hai Quản trị cùng sửa một Site thì người lưu sau ghi đè danh sách người dùng.
