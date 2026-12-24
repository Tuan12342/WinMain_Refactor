# Code review: phase 10, triển khai và vận hành

**Điểm: 7,9/10. PASS (ngưỡng 7,0), 0 critical, 8 warning.** Nên sửa W1 đến W5 trước khi lên máy chủ thật.

## Phạm vi
- Range: working tree so với HEAD `da918e2`, gồm file chưa track, bỏ `plans/`.
- File: 58 thay đổi = 58 đã đọc + 0 bỏ qua. Có đọc thêm `compose.yaml`, `compose.override.yaml`, `docker/db/`.
- Không chạy lại test suite, không đụng `winmain-cmms-*`, `atlas*`, `cmms-prodtest`.
- Đã thử bằng container dùng một lần (`--rm --network none`): so giờ `BACKUP_AT`, hàm `copy_missing` trích nguyên từ repo, error log của nginx. Đã dựng rồi xoá một image thử `review-idtest`.

Nhãn: **[Đã thử]** chạy và thấy; **[Đọc mã]** chắc chắn theo luồng mã, chưa chạy; **[Nghi]** cần thử trên Linux thật.

## Critical
Không có.

## Warning

**W1. Rollback không lùi cấu hình nginx, script sao lưu, compose. [Đọc mã]**
`scripts/rollback.sh:19-21`, `compose.prod.yaml:49,82`
Chỉ image được lùi; `docker/nginx`, `docker/backup` gắn thẳng từ thư mục mã nguồn.
Tình huống: bản mới có lỗi cú pháp trong `app.conf`. Web đã dừng, DB đã migrate, nginx không lên. `deploy.sh` bảo chạy `rollback.sh`; script tạo lại nginx với đúng file hỏng đó và lỗi tiếp. Người dùng không thấy cả trang bảo trì.
Sửa: lùi mã nguồn về commit của image (`APP_VERSION`) trước khi `open_site`, hoặc đưa cấu hình vào image có nhãn. Tối thiểu: chạy `nginx -t` với cấu hình mới trước `maintenance_on` (bắt luôn lỗi thiếu chứng chỉ), và ghi bước `git checkout` vào tài liệu.

**W2. Tài liệu bảo chạy `rollback.sh` khi web chỉ bị sập, làm hệ thống lùi nhầm phiên bản. [Đọc mã]**
`docs/deployment-guide.md:141`, `scripts/rollback.sh:8-12`, `docker/nginx/app.conf:10`
Trang "Hệ thống đang tạm ngừng" hiện cả khi gặp 502, không chỉ khi bật bảo trì.
Tình huống: DB hết đĩa nên web sập, không có cập nhật nào. Không có cờ bảo trì và `runtime == good`, nên script chọn `previous`: mã cũ chạy trên schema mới, nguyên nhân thật vẫn còn.
Cùng gốc: chạy lại `deploy.sh` với image không đổi mà lỗi trước `maintenance_on` (ví dụ `up --wait db`, dòng 31) thì lời khuyên rollback cũng dẫn tới `previous`.
Sửa: tách hai trường hợp trong tài liệu; `rollback.sh` in phiên bản đích và hỏi xác nhận khi chọn `previous`.

**W3. `restore.sh` tắt hệ thống trước khi kiểm bản sao lưu, lỗi thì không chỉ cách mở lại. [Đọc mã]**
`scripts/restore.sh:14-16`, `docker/backup/choose-set.sh:7-13`
Tình huống: dán sai tên hai lần, hoặc bản hỏng checksum. Bảo trì đã bật, `web`, `scheduler`, `backup` đã dừng; script thoát với "Không có bản sao lưu" hoặc lỗi sha256sum. Không có câu nào nói DB còn nguyên và phải chạy gì. Lỗi `pg_restore` hay `tar` giữa chừng cũng vậy. `backup` nằm im tới khi có người chạy `open_site`.
Sửa: kiểm tên và checksum trước `maintenance_on`; thêm `trap` như `deploy.sh`, nói rõ DB đã đổi hay chưa và lệnh mở lại.

**W4. Một bản lỗi hoặc ổ thứ hai đầy chặn mọi bản mới hơn. [Đã thử phần chặn; Đọc mã phần ổ đầy]**
`docker/backup/backup.sh:58-65`
- Vòng lặp đi từ cũ tới mới và `return 1` ở lỗi đầu tiên. Thử 3 bản, bản cũ nhất hỏng: không bản nào được chép.
- Glob `/backups/[0-9]*` rộng hơn mẫu của `prune.sh:29`. Thử thư mục `2025-tai-lieu`: `copy=failed`, và sẽ lỗi mãi vì `prune` không xoá nó. Trang trạng thái lại bảo "Kiểm tra ổ đĩa".
- `prune.sh /backup-copy` chỉ chạy khi mọi bản đã chép xong. Ổ đầy thì chép lỗi, không dọn, nên không tự thoát được.
Hậu quả: máy chủ cháy thì nơi thứ hai chỉ có bản cũ. Trang trạng thái có báo đỏ, nên không im lặng hoàn toàn.
Sửa: dùng chung mẫu tên với `prune`; chép từ mới tới cũ; lỗi một bản thì ghi nhận rồi `continue`; luôn dọn, kể cả khi có bản lỗi.

**W5. Bản sao lưu có thể làm đầy đĩa của DB. [Đọc mã]**
`docker/backup/backup.sh:38,47`, `docs/deployment-guide.md:12,88`, `apps/operations/views.py:17`
Mỗi bản chứa toàn bộ media và giữ tới 32 bản (14 + 8 + 5 + 5). 1 GB ảnh thành khoảng 32 GB, trong khi tài liệu yêu cầu 40 GB và `BACKUP_DIR` mặc định cùng đĩa với DB. Hết đĩa thì PostgreSQL dừng. Dọn chỉ chạy sau khi tạo xong bản mới, nên khi đã đầy thì mọi lần sau đều lỗi trước bước dọn.
Sửa: kiểm chỗ trống trước khi tạo (ít nhất bằng bản gần nhất cộng dự phòng); ghi công thức dung lượng vào tài liệu; khuyên đặt `BACKUP_DIR` ở đĩa khác.

**W6. Log nginx vẫn chứa từ khoá tìm kiếm, trái với tài liệu. [Đã thử]**
`docker/nginx/common.conf:5-9`, `docs/deployment-guide.md:146`, `docs/project-architecture.md` (mục log)
Chỉ access log bỏ phần sau `?`. Khi upstream lỗi, error log ghi: `request: "GET /lists/work-orders/?q=NGUYEN-VAN-A HTTP/1.1"`. Cảnh báo "buffered to a temporary file" của trang lớn cũng kèm dòng request ([Nghi], theo hành vi nginx, chưa thử).
Sửa: `error_log /dev/stderr crit;` ở mức server (đổi lại mất lỗi upstream; access log vẫn có mã 502), hoặc sửa câu trong tài liệu cho đúng.

**W7. Ổ mạng gắn sau khi container đã chạy thì container không thấy. [Nghi, theo ngữ nghĩa bind mount của Linux]**
`compose.prod.yaml:87`, `docs/deployment-guide.md:90-94`
Tình huống: máy khởi động lại, Docker lên trước NAS, hoặc NAS rớt rồi gắn lại. Container giữ thư mục cũ và báo thiếu `.cmms-backup-target` mỗi ngày, trong khi quản trị `ls` trên máy chủ thấy đủ. Windows không lộ lỗi này. File đánh dấu ngăn được việc chép nhầm chỗ, nhưng không tự hồi phục.
Sửa: ghi `docker compose restart backup` vào mục 4 và mục 7; hướng dẫn cho Docker chờ mount (`RequiresMountsFor=`).

**W8. `deploy.sh` nói sai trạng thái khi chạy lại lúc đang bảo trì. [Đọc mã]**
`scripts/deploy.sh:16-19`
- Sau `restore.sh` hoặc migrate lỗi, chạy lại `deploy.sh` mà mất Internet (`build --pull`): báo "Chưa đổi gì trên hệ thống đang chạy", nhưng hệ thống đang đóng.
- Cài lần đầu mà migrate lỗi: bảo phục hồi "bản ...-deploy ở trên", nhưng không có bản nào.
- Migrate lỗi rồi thử lại mà không phục hồi: bản `-deploy` mới chụp DB có thể đã migrate một phần. Tài liệu bảo dùng bản "vừa tạo", tức là sai bản. Sau 5 lần thử, bản `-deploy` sạch bị dọn (`prune.sh:24`); chỉ còn bản ngày.
Sửa: xem cờ bảo trì và biến `installed` trong `explain`; đang dở thì cảnh báo và không tạo thêm bản `-deploy`.

## Suggestion

- **S1. `BACKUP_AT` không được kiểm. [Đã thử]** `docker/backup/loop.sh:8`. So chuỗi, nên `2:00` chỉ đúng từ 20:00 trở đi: sao lưu chạy lúc 20:00. Đặt sau 23:50 thì vòng ngủ 10 phút có thể nhảy qua nửa đêm và bỏ cả ngày [Đọc mã]. Kiểm `^([01][0-9]|2[0-3]):[0-5][0-9]$` khi khởi động.
- **S2. Rollback gắn nhãn `good` trước khi biết chạy được. [Đọc mã]** `scripts/rollback.sh:19-21`. Bản cũ không lên thì image vừa chạy mất hết nhãn, phải dựng lại. Chuyển dòng 20 xuống sau `open_site`. Chạy rollback lần hai vẫn báo "Xong" dù không lùi thêm.
- **S3. Quyền file trên Linux. [Đọc mã]** `docker/backup/backup.sh:5`. Bản sao lưu thuộc root, quyền 700. Người quản trị không phải root không đọc hay chép được (`docs/deployment-guide.md:119`). Tài liệu chưa nhắc `sudo` hay nhóm `docker`.
- **S4. NAS dùng NFS `root_squash`. [Nghi]** `DAC_OVERRIDE` không có tác dụng phía máy NAS nên ghi bị từ chối. Ghi yêu cầu quyền vào tài liệu.
- **S5. IPv6. [Nghi]** Người dùng vào bằng IPv6 có thể bị Docker quy về một IP gateway, nên lại khoá lẫn nhau. Bảng ở `docs/deployment-guide.md:10` ghi "Có" cho Linux không kèm điều kiện.
- **S6. nginx và PostgreSQL không được vá. [Đọc mã]** `scripts/deploy.sh:28` chỉ `--pull` image nền của web. Thêm `docker compose pull db nginx backup` vào việc hằng tháng.
- **S7. Image cũ không được dọn. [Đọc mã]** Mỗi lần cập nhật để lại một image. Thêm `docker image prune` vào mục 6.
- **S8. Rollback sau migrate thành công** chạy mã cũ trên schema mới. Ghi quy ước: migration phải tương thích với bản liền trước.
- **S9. `DJANGO_HTTPS=TRUE`, `ok`, `y`. [Đọc mã]** `docker/nginx/start.sh:6` không nhận, nhưng `django-environ` nhận. Django chuyển sang HTTPS trong khi nginx chỉ mở HTTP.
- **S10. Chép nơi thứ hai lỗi thì chờ tới hôm sau. [Đọc mã]** `backup.sh` thoát 0 khi `copy=failed`, healthcheck vẫn xanh; chỉ trang trạng thái báo.
- **S11. Image ID với containerd image store. [Nghi]** Nếu ID đổi dù mã không đổi, chạy lại `deploy.sh` sau khi sửa `.env` sẽ ghi đè `previous` bằng cùng mã. Trên máy này (overlay2) ID giữ nguyên qua hai lần dựng. Thử lại trên máy chủ.

## Đã kiểm, không có vấn đề
- `X-Real-IP`: nginx luôn ghi đè, web không mở cổng, chỉ bật khi `BEHIND_PROXY`.
- Trang trạng thái: cần `accounts.change_user`; trong `roles.py` chỉ cột quản trị có quyền trên `accounts.user`. Không lộ secret.
- `send_file`: ba nơi gọi đều kiểm quyền trước; file mất trả 404.
- `certs/`, `backups/`, `.env` bị git và Docker build bỏ qua.
- Script đều gọi qua `bash`/`sh` nên không cần bit thực thi; `.gitattributes` ép LF.
- `snapshot.sql` bắt được `pg_dump` lỗi; `restore.sh` chỉ đổi tên DB sau khi số dòng khớp và giữ DB cũ.
- 20 nhãn nút, menu trong `user-guide.md` lấy mẫu đều có trong mã.
- floor-guard báo 2 `noqa` mới (`load_test.py:48`, `test_backup_scripts.py:16`): hợp lý, địa chỉ và lệnh không đến từ người dùng ứng dụng.

## Thay đổi hành vi
- File đính kèm bị mất trên đĩa: trước là lỗi 500 ở tải đính kèm và ảnh phiếu, nay 404 (`apps/core/files.py:18`).
- `gunicorn --timeout`: 30 giây thành 120 giây (`Dockerfile:41`).
- `check.sh`: `check --deploy` nay đỏ từ mức WARNING, nhưng tắt W005 và W021 (HSTS subdomain, preload) có lý do (`config/settings/production.py:31`).

## Test Coverage Gaps

| File | Cần | Ưu tiên |
|---|---|---|
| `docker/backup/backup.sh` (`copy_missing`) | Bản hỏng, thư mục lạ, ổ đầy | HIGH |
| `scripts/rollback.sh`, `scripts/deploy.sh` | Chọn `good`/`previous`, thông báo theo trạng thái | HIGH |
| `scripts/restore.sh` | Tên sai, checksum sai: hệ thống không bị tắt | HIGH |
| `docker/backup/loop.sh` | `BACKUP_AT` sai dạng, sát nửa đêm | MEDIUM |

## Điểm

| Tiêu chí | Điểm | Căn cứ |
|---|---|---|
| Correctness | 7 | W1 đến W5: đường lỗi, chưa thấy đường mất dữ liệu trực tiếp |
| Security | 8 | Ranh giới proxy và file tốt; W6 |
| Maintainability | 8,5 | Script ngắn, chú thích nêu lý do |
| Performance | 8,5 | p95 1,38 giây (số được cung cấp); W5 |
| Test Coverage | 7 | Python tốt; script vận hành chỉ có test cho `prune` |
| Code Style | 9 | Nhất quán |
| **Tổng** | **7,9** | **PASS** |

## Ngoài phạm vi
- Mã hoá bản sao lưu: tài liệu đã nói rõ là không có.
- Đưa lên máy chủ thật (bước 9): chờ người dùng chọn máy.

## Câu hỏi còn mở
1. Máy chủ thật là Linux hay Windows? Linux thì cần thử W7, S3, S4, S5 trên máy đó.
2. Dung lượng ảnh dự kiến sau một năm? Quyết định W5 nặng tới đâu.

`mark-evidence.cjs` chưa chạy: lệnh này ghi trạng thái workflow và mở cổng commit, vượt giới hạn chỉ đọc của lượt review này.
