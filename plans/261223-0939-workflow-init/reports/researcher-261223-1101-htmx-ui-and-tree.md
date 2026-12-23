# Nghiên cứu: HTMX, Tabler, thư viện JS, cây tài sản

Ngày 23/12/2026. [V] = đã tra trong ngày, [K] = kiến thức sẵn có, chưa tra lại. Phiên chính ghi lại từ báo cáo của tác nhân.

| Phần | Chọn | Ghi chú |
|---|---|---|
| HTMX | 2.0.11 [V] | 4.0.2 mới ở nhánh `next`. https://htmx.org/ |
| django-htmx | 1.29.0, MIT [V] | Hỗ trợ Django 5.2. https://pypi.org/project/django-htmx/ |
| Tabler | `@tabler/core` 1.8.5, MIT [V] | Cần `tabler.min.css`, `tabler.min.js`. JS đã gồm Bootstrap, không nạp thêm. Phiên bản Bootstrap chính xác UNVERIFIED (5.x) |
| Kéo thả | SortableJS 1.15.7, MIT [V] | |
| Lịch | FullCalendar 7.2.0, phần standard MIT [V] | Premium mới có timeline, in lịch. Bộ file v7 không cần build: UNVERIFIED, thử trước |
| Biểu đồ | Apache ECharts 6.1.0, Apache-2.0 [V] | Có sẵn trục thời gian; Chart.js cần thêm date adapter |
| Ô chọn | Tom Select 2.7.0, Apache-2.0 [V] | Nạp từ máy chủ, endpoint lọc theo quyền, chỉ mục `pg_trgm` |
| Bộ lọc | django-filter 26.2, BSD [V] | Phần nhóm nhiều cấp tự viết; django-tables2 không có nhóm lười nhiều cấp [K] |
| Cây | django-treebeard 7.0.3 `MP_Node`, Apache-2.0 [V] | ltree còn thử nghiệm; django-mptt ở chế độ bảo trì |

- CSRF: `<body hx-headers='{"x-csrftoken": "{{ csrf_token }}"}'>`.
- `htmx-config`: `allowEval`, `allowScriptTags`, `includeIndicatorStyles` = false; `selfRequestsOnly` = true; `historyCacheSize` = 0. CSP trên Django 5.2 cần `django-csp` [K].
- Quyền theo Site: OR các `path__startswith`. **Không có Site thì trả `.none()`**, vì `Q()` rỗng cho xem hết.
- Khoá khi ghi cây đồng thời [K]. Treebeard trên PostgreSQL 18: UNVERIFIED, test trên PG 18.
