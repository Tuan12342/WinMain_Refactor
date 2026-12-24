# WinMain CMMS

Web quản lý bảo trì: tài sản, yêu cầu sửa chữa, phiếu công việc, kế hoạch bảo trì, thông số vận hành, báo cáo. Viết bằng Django 5.2, HTMX và PostgreSQL 18, chạy bằng Docker Compose.

| Bạn muốn | Đọc |
|---|---|
| Cài lên máy chủ, cập nhật, sao lưu, phục hồi | [docs/deployment-guide.md](docs/deployment-guide.md) |
| Dùng phần mềm, theo từng vai trò | [docs/user-guide.md](docs/user-guide.md) |
| Hiểu mã nguồn trước khi sửa | [docs/project-architecture.md](docs/project-architecture.md) |
| Biết phần mềm phải làm gì | [docs/project-spec.md](docs/project-spec.md) |

## Chạy trên máy phát triển

Cần Docker Desktop và Git. Trên Windows, gõ các lệnh trong Git Bash.

```bash
cp .env.example .env      # điền DJANGO_SECRET_KEY, POSTGRES_PASSWORD, APP_DB_PASSWORD
docker compose up -d      # mở http://localhost:8000
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed_demo    # dữ liệu mẫu, không bắt buộc
```

Lệnh trên bật chế độ phát triển. Máy chủ thật cài theo cách khác: xem tài liệu triển khai.

## Kiểm tra trước khi commit

```bash
bash scripts/check.sh                                      # lint, kiểu, bảo mật, test
docker compose --profile e2e run --rm e2e pytest -m e2e    # trình duyệt thật
```
