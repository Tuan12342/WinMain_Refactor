# Kiến trúc dự án

Đã có khung, đăng nhập (phase 1), phân quyền, Site, cây tài sản, danh mục (phase 2). Kế hoạch P1: `plans/261223-0939-workflow-init/plan.md`; mô hình dữ liệu: `data-model.md` cùng thư mục.

`Trình duyệt → Django 5.2 (HTMX) → PostgreSQL 18`, cộng một container chạy tác vụ nền 10 phút/lần. Triển khai bằng Docker Compose.

## Cấu trúc mã

| Chỗ | Việc |
|---|---|
| `config/settings/` | `base`, `development`, `test`, `production`; bí mật chỉ lấy từ biến môi trường |
| `apps/core/` | layout, menu (`navigation.py`), `/healthz`, `run_scheduler` |
| `apps/accounts/` | `User`, đăng nhập, khoá sau 5 lần sai (`lockout.py`), buộc đổi mật khẩu (`middleware.py`) |
| `apps/accounts/roles.py` | Bảng vai trò và quyền; `sync_roles` ghi vào DB, chạy sau mỗi lần `migrate` |
| `apps/core/crud/` | Màn hình danh mục khai báo bằng `CatalogDefinition` trong `catalog_definitions.py` của từng app |
| `apps/catalogs/` | Bảng danh mục |
| `apps/assets/` | `Asset`, `AssetCategory`, `Site`, `Project`; `scoping.py` lọc theo Site; `services.py` ghi cây |
| `static/third_party/` | HTMX, Tabler, font. Đổi phiên bản trong `scripts/update_third_party.py` rồi chạy lại |

- Mọi trang mặc định cần đăng nhập; trang công khai phải ghi `@login_not_required`.
- Quyền có hai lớp, view phải qua cả hai: Django permission cho hành động, `visible_to(user)` cho dữ liệu. Không viết lọc Site riêng.
- Ô chọn bản ghi có phạm vi dùng `ScopedModelChoiceField`; trang chi tiết dùng `ScopedDetailMixin`.
- Ghi cây tài sản chỉ qua `services.py`: khoá cây → đọc lại nút → kiểm tra → ghi.
- Mọi view có dữ liệu phải khai `scope`; mọi bảng mới phải phân loại trong `tests/scoping.py`. Quên thì test đỏ.
- CSP cấm script và style nội tuyến, cấm nguồn ngoài.
- Ứng dụng dùng tài khoản PostgreSQL riêng, không phải superuser.
- FullCalendar 7.2.0 đã thử bằng thẻ script dưới CSP này: chạy được (`all/global.js` + theme classic + locale `vi`). Cần trình duyệt có `Temporal`.

## Chạy và kiểm tra

```bash
cp .env.example .env        # rồi điền các giá trị trống
docker compose up -d        # http://localhost:8000
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed_demo   # dữ liệu mẫu, in mật khẩu ra màn hình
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
