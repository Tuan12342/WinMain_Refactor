---
spec_id: phase-01-foundation-and-login
status: completed
claimed_at: ""
docs_synced_at: "2026-12-23"
tags: [infra, auth, frontend]
acceptance_criteria:
  - "✅ docker compose up chạy được web, db, scheduler trên máy Windows; /healthz trả 200 khi web và DB tốt"
  - "✅ Đăng nhập, đăng xuất, bắt đổi mật khẩu lần đầu hoạt động; trang chưa đăng nhập đều chuyển về đăng nhập"
  - "✅ Lệnh kiểm tra chung (ruff, mypy, pytest, quét secret, quét thư viện) chạy xong không lỗi"
---

# Phase 1: Nền tảng và đăng nhập

## Overview
Dựng khung dự án chạy được trong Docker, có đăng nhập và layout Tabler. Chưa có nghiệp vụ.

## Requirements
- Cấu hình và mật khẩu chỉ lấy từ biến môi trường; có `.env.example`, không commit `.env`.
- `USE_TZ=True`, `TIME_ZONE="Asia/Ho_Chi_Minh"`, `LANGUAGE_CODE="vi"`.
- `AUTH_USER_MODEL = "accounts.User"` có `must_change_password` **ngay từ migration đầu tiên**.
- Chỉ dùng file tĩnh trong dự án, không CDN.



























<!-- AUTO-UI-SECTION-REQUIREMENTS-START -->
### UI Requirements Snapshot

- Critical flows: Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng | Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số | Nhập thông số → cập nhật lịch sử và biểu đồ
- State model: empty | loading | error | success | disabled
- Selected concept: Tự viết web app
- Trust signal: Queue state, selected record state, and audit state must stay in sync.
- Trust signal: Bulk and risky actions need clear confirmation and recovery.
- Trust signal: Degraded system state should use durable messaging, not transient toasts.
<!-- AUTO-UI-SECTION-REQUIREMENTS-END -->



























## Architecture
```
config/            settings/{base,development,production,test}.py, urls.py, wsgi.py
apps/core/         layout, healthz, middleware, tiện ích dùng chung
apps/accounts/     User, đăng nhập, đổi mật khẩu
templates/  static/{css,js,third_party}/  tests/
Dockerfile  compose.yaml  compose.override.yaml  pyproject.toml  uv.lock  scripts/check.sh
```
- Compose: `db` (postgres:18, volume ở `/var/lib/postgresql`), `web`, `scheduler` (cùng image, phase 8 mới có việc thật).
- Image `python:3.13-slim` + `libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`, người dùng không phải root.
- Middleware: Session → Csrf → Authentication → LoginRequired → `ForcePasswordChangeMiddleware` → Htmx.



























<!-- AUTO-UI-SECTION-ARCHITECTURE-START -->
### UI Architecture Snapshot

- Notification behaviors: Toast báo đã lưu; lỗi chặn thao tác hiện thành thông báo cố định trong form
- Responsive strategy: Ưu tiên máy tính; danh sách phiếu, form phiếu, gửi yêu cầu và nhập thông số dùng được ở bề ngang 375px
- Architecture guardrail: Keep filters, queue, detail, and audit layers connected.
- Architecture guardrail: Model saved views and queue transitions before visual polish.
<!-- AUTO-UI-SECTION-ARCHITECTURE-END -->



























<!-- AUTO-UI-PHASE-START -->
## UI Implementation Contract

- Phase focus: `quality`
- Source artifact: `plans\261223-0939-workflow-init\design\design-system\261223-0939-workflow-init\PLAN-READY-UI.md`
- Structured source: `plans\261223-0939-workflow-init\design\design-system\261223-0939-workflow-init\design-system.json`
- Domain Pack: operations
- Selected Concept: Tự viết web app
- Critical Flows: Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng | Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số | Nhập thông số → cập nhật lịch sử và biểu đồ
- State Model: empty | loading | error | success | disabled
- Accessibility Constraints: Tương phản chữ 4.5:1 | Dùng được bằng bàn phím, thấy rõ focus | Trạng thái luôn có chữ, không chỉ dựa vào màu | Vùng bấm tối thiểu 24px, 44px trên điện thoại
- State Matrix: empty | loading | error | success | disabled
- Notification Behaviors: Toast báo đã lưu; lỗi chặn thao tác hiện thành thông báo cố định trong form
- Trust Signals: Queue state, selected record state, and audit state must stay in sync. | Bulk and risky actions need clear confirmation and recovery. | Degraded system state should use durable messaging, not transient toasts.
- Domain Success Checks: Users can triage without losing context. | Audit state survives queue transitions. | Risky actions remain recoverable after confirmation.
- Plan Acceptance Gates: Confirm the primary user and the riskiest task path. | Confirm navigation depth before detailing visuals. | Choose one concept direction to carry into final UI spec: Command Center, Calm Analyst, Decision Desk. | Lock button, modal, and notification behavior before visual polish. | SC-001 | SC-002 | SC-003 | SC-004
<!-- AUTO-UI-PHASE-END -->


























## Implementation Steps
1. `git init`, `.gitignore` (thêm `.env`, thư mục media, bản sao lưu). Hỏi người dùng trước khi tạo remote.
2. `pyproject.toml` bằng uv, ghim phiên bản theo `reports/researcher-261223-1101-*.md`; nhóm dev: pytest, pytest-django, pytest-xdist, factory-boy, ruff, mypy, django-stubs, pip-audit, playwright.
3. Dockerfile, Compose, healthcheck db bằng `pg_isready -h 127.0.0.1`.
4. Settings tách 4 file; `production` đọc `DJANGO_HTTPS` để bật cookie an toàn và chuyển hướng HTTPS.
5. `accounts.User`; trang đăng nhập, đăng xuất, đổi mật khẩu. `ForcePasswordChangeMiddleware`: còn cờ thì chỉ cho vào trang đổi mật khẩu và đăng xuất; yêu cầu HTMX nhận `HX-Redirect`.
6. Khoá đăng nhập tạm sau 5 lần sai trong 15 phút theo tên đăng nhập + IP (bảng `LoginAttempt`, không thêm dịch vụ ngoài).
7. Chép HTMX, Tabler, font vào `static/third_party/` kèm file ghi phiên bản, giấy phép. Thử FullCalendar v7 nạp bằng thẻ script; không được thì dùng v6.
8. `templates/base.html`: sidebar, thanh trên, vùng toast `aria-live`, `hx-headers` CSRF, thẻ `htmx-config`; CSP bằng `django-csp`, không cho script nội tuyến.
9. Trang lỗi 403, 404, 500 tiếng Việt.
10. `scripts/check.sh`: chạy song song ruff, mypy, kiểm tra migration thiếu, quét secret (gitleaks chạy bằng Docker), pip-audit; sau đó pytest. In rõ mục nào lỗi.



























<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-START -->
### UI Validation Checklist

- [ ] Exercise critical flows: Yêu cầu sửa chữa → phiếu → kiểm tra → mở → thực hiện → gửi đóng → duyệt đóng | Kế hoạch được duyệt → tự sinh phiếu theo lịch hoặc ngưỡng thông số | Nhập thông số → cập nhật lịch sử và biểu đồ
- [x] Verify accessibility constraints: Tương phản chữ 4.5:1 | Dùng được bằng bàn phím, thấy rõ focus | Trạng thái luôn có chữ, không chỉ dựa vào màu | Vùng bấm tối thiểu 24px, 44px trên điện thoại
- [ ] Validate state matrix coverage: empty | loading | error | success | disabled
- [ ] Verify domain outcome: Users can triage without losing context.
- [ ] Verify domain outcome: Audit state survives queue transitions.
- [ ] Verify domain outcome: Risky actions remain recoverable after confirmation.
<!-- AUTO-UI-SECTION-IMPLEMENTATION-STEPS-END -->



## Success Criteria
- [x] `docker compose up -d` rồi `curl /healthz` trả 200, có kiểm tra kết nối DB.
- [x] Test `test_anonymous_redirected`, `test_must_change_password_blocks_all_pages`, `test_lockout_after_five_failures`, `test_htmx_session_expired_gets_hx_redirect` đạt.
- [x] Trình duyệt không báo lỗi CSP, không gọi ra Internet.
- [x] `scripts/check.sh` thoát mã 0.



























<!-- AUTO-UI-SECTION-SUCCESS-CRITERIA-START -->
### UI Success Checks

- Accessibility constraints: Tương phản chữ 4.5:1 | Dùng được bằng bàn phím, thấy rõ focus | Trạng thái luôn có chữ, không chỉ dựa vào màu | Vùng bấm tối thiểu 24px, 44px trên điện thoại
- State matrix: empty | loading | error | success | disabled
- Plan acceptance gates: Confirm the primary user and the riskiest task path. | Confirm navigation depth before detailing visuals. | Choose one concept direction to carry into final UI spec: Command Center, Calm Analyst, Decision Desk. | Lock button, modal, and notification behavior before visual polish. | SC-001 | SC-002 | SC-003 | SC-004
- Domain success check: Users can triage without losing context.
- Domain success check: Audit state survives queue transitions.
- Domain success check: Risky actions remain recoverable after confirmation.
<!-- AUTO-UI-SECTION-SUCCESS-CRITERIA-END -->



























## Risk Assessment
- Bind mount trên Windows chậm: mã nguồn mount, thư viện Python nằm trong image.
- PostgreSQL 18 đổi đường dẫn dữ liệu: gắn sai chỗ thì mất dữ liệu khi tạo lại container. Test bằng cách tạo lại container `db` và đọc lại dữ liệu.

## Kết quả (23/12/2026)
- `scripts/check.sh` thoát mã 0; 45 test thường và 4 test trình duyệt (1366px, 375px, axe) đạt. Review 8,5/10, 0 lỗi nghiêm trọng; các lỗi vừa và nhẹ đã sửa kèm test.
- Tạo lại container `db`: dữ liệu còn. Mất DB: `/healthz` trả 503.
- FullCalendar 7.2.0 chạy bằng thẻ script dưới CSP; chép vào dự án ở phase dùng tới lịch.
- Khác kế hoạch: `HtmxMiddleware` đứng trước nhóm đăng nhập, vì nhóm này cần `request.htmx`; pytest chạy 2 tiến trình vì máy có 8GB RAM.
- Các mục UI còn trống ở trên thuộc luồng nghiệp vụ của phase sau.
