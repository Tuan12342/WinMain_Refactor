# Hướng dẫn triển khai và vận hành

Dành cho người quản trị máy chủ. Mọi lệnh gõ trong thư mục mã nguồn; trên Windows dùng Git Bash.

## 1. Chọn máy chủ

| | Linux (nên chọn) | Windows với Docker Desktop |
|---|---|---|
| Tự chạy lại khi khởi động máy | Có | Chỉ sau khi có người đăng nhập Windows |
| Khoá đăng nhập theo từng máy | Có | **Không**: Docker Desktop che IP, mọi người chung một địa chỉ. Ai nhập sai 5 lần tên của người khác thì người đó bị khoá 15 phút |

Cần: 2 nhân CPU, 4 GB RAM, Internet lúc cài và cập nhật. Đĩa: 20 GB, cộng khoảng **30 lần dung lượng ảnh và file đính kèm**, vì mỗi bản sao lưu chứa trọn các file đó. Ví dụ có 3 GB file thì cần 110 GB. Nên để `BACKUP_DIR` ở ổ khác với dữ liệu. Phần mềm: Docker Engine kèm Compose từ 2.27, Git, `openssl`.

Trên Linux, cho Docker tự chạy cùng máy: `sudo systemctl enable --now docker`.

## 2. Cài lần đầu

**Bước 1. Lấy mã nguồn.** Dùng `git clone` nếu có kho Git. Nếu không, tạo một file trên máy phát triển rồi chép sang:

```bash
git bundle create cmms.bundle HEAD main      # máy phát triển
git clone cmms.bundle winmain-cmms           # máy chủ
cd winmain-cmms
```

**Bước 2. Tạo cấu hình.**

```bash
cp .env.example .env
chmod 600 .env
openssl rand -hex 32     # chạy 3 lần, mỗi lần cho một giá trị bên dưới
```

Mở `.env` và điền:

| Biến | Giá trị |
|---|---|
| `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `APP_DB_PASSWORD` | Ba chuỗi vừa sinh, khác nhau |
| `DJANGO_ALLOWED_HOSTS` | Tên miền hoặc IP người dùng gõ, ví dụ `cmms.noibo.local,192.168.1.10` |
| `DJANGO_HTTPS` | `True` nếu làm Bước 3 |
| `COMPOSE_PATH_SEPARATOR`, `COMPOSE_FILE` | Bỏ dấu `#` ở đầu cả hai dòng. **Bắt buộc**: thiếu chúng thì `docker compose up` bật chế độ phát triển |
| `BACKUP_COPY_DIR` | Nơi giữ bản sao lưu thứ hai, xem mục 4 |

Cất một bản `.env` ở nơi an toàn ngoài máy chủ. Bản sao lưu không chứa file này.

**Bước 3. Bật HTTPS (nên làm).** Chạy HTTP thì mật khẩu đi trong mạng không mã hoá, ai nghe được mạng là đọc được. Chọn một cách:

- *Chứng chỉ nội bộ*, khi chỉ dùng trong nhà máy. Nêu mọi tên và IP người dùng sẽ gõ:
  ```bash
  bash scripts/make-internal-cert.sh cmms.noibo.local 192.168.1.10
  ```
  Cài `certs/ca/ca.crt` lên từng máy người dùng, vào mục "Trusted Root Certification Authorities". Giữ kín `certs/ca/ca.key`: ai có nó thì giả được trang web với các máy đã cài.
- *Chứng chỉ của tên miền thật*: chép vào `certs/server/fullchain.pem` và `certs/server/privkey.pem`.

**Bước 4. Cài.**

```bash
bash scripts/deploy.sh
docker compose exec web python manage.py createsuperuser
```

**Bước 5. Kiểm tra.** Mở trang web, đăng nhập, vào **Cấu hình → Trạng thái hệ thống**. Trang này phải không có cảnh báo đỏ, và "Địa chỉ của bạn mà máy chủ thấy" phải là IP máy bạn. Nếu là `172.…` thì máy chủ không thấy IP thật và mọi người chung một lượt nhập sai mật khẩu. Sau đó tạo Site và người dùng theo [user-guide.md](user-guide.md).

## 3. Cập nhật phiên bản

```bash
git pull                    # hoặc: git pull /đường/dẫn/cmms.bundle main
bash scripts/deploy.sh
```

Script dựng image trước, rồi mới bật trang bảo trì, dừng ghi, sao lưu, cập nhật DB, khởi động, và mở lại. Người dùng chỉ phải chờ từ lúc có trang bảo trì.

Nếu lỗi, script nêu bước lỗi và lệnh cần chạy. Sửa xong thì chạy lại `deploy.sh` được, kể cả khi trang bảo trì đang bật.

| Lỗi ở | Làm gì |
|---|---|
| Chuẩn bị (dựng image, kiểm cấu hình) | Không cần làm gì, hệ thống cũ vẫn chạy |
| Sao lưu, khởi động | `bash scripts/rollback.sh` |
| Cập nhật cơ sở dữ liệu | `bash scripts/restore.sh <tên bản mà script vừa nêu>`, rồi `bash scripts/rollback.sh` |
| Cập nhật xong mới thấy lỗi | `bash scripts/rollback.sh`. **Không phục hồi DB**: sẽ mất những gì người dùng vừa nhập |

`rollback.sh` chỉ lùi được một phiên bản, và chỉ lùi ứng dụng. Cấu hình nginx, script sao lưu vẫn theo mã nguồn trong thư mục; muốn lùi cả chúng thì `git checkout <phiên bản cũ>` rồi chạy `deploy.sh`.

**Lùi về bản trước khi có tab "Tồn từ web cũ", rồi cập nhật lại.** Bản cũ không biết dấu tồn, nên phiếu cũ đã được xử lý trong lúc lùi vẫn bị coi là tồn. Cập nhật lại xong thì chạy một lần:

```bash
docker compose exec -T web python manage.py shell -c "
from apps.core.models import ChangeLog
from apps.workorders.models import WorkOrder
moved = ChangeLog.objects.filter(content_type__app_label='workorders', content_type__model='workorder', field='status', legacy_id=None)
print(WorkOrder.objects.filter(is_backlog=True, pk__in=moved.values('object_id')).update(is_backlog=False))"
```

## 4. Sao lưu

Container `backup` sao lưu lúc 02:00 mỗi ngày (đổi bằng `BACKUP_AT`). Máy tắt vào giờ đó thì sao lưu ngay khi bật lại. Mỗi bản là một thư mục trong `backups/`, gồm cơ sở dữ liệu và toàn bộ file đính kèm.

Giữ lại: 14 bản ngày, thêm 8 bản tuần cũ hơn, 5 bản trước khi cập nhật, 5 bản chạy tay.

**Nơi thứ hai.** Máy chủ hỏng đĩa thì mất cả dữ liệu lẫn bản sao lưu trên đó, nên cần một ổ khác hoặc thư mục mạng:

1. Gắn ổ vào máy chủ, ví dụ ở `/mnt/nas/cmms`.
2. Tạo file đánh dấu: `touch /mnt/nas/cmms/.cmms-backup-target`. Không thấy file này thì script báo lỗi thay vì chép nhầm vào đĩa của máy chủ khi ổ bị rớt.
3. Đặt `BACKUP_COPY_DIR=/mnt/nas/cmms` trong `.env`, rồi chạy `docker compose up -d backup`.

Ổ được gắn lại sau khi container đã chạy thì container không thấy. Khi trang trạng thái báo chép lỗi, gắn lại ổ rồi chạy `docker compose restart backup`. Bản còn thiếu được chép bù ở lần sao lưu kế tiếp.

Bản sao lưu chứa toàn bộ dữ liệu và không được mã hoá. Trên Linux chúng thuộc về `root`, muốn xem hay chép phải dùng `sudo`. Trên Windows và ổ mạng, tự đặt quyền chỉ cho người quản trị.

```bash
docker compose exec backup bash /scripts/backup.sh    # sao lưu ngay
bash scripts/restore-test.sh                          # phục hồi thử bản mới nhất
```

`restore-test.sh` nạp bản sao lưu vào một DB tạm, so số dòng từng bảng và kiểm đủ file. Nó không đụng tới dữ liệu thật. **Chạy mỗi tháng một lần**: bản sao lưu chưa phục hồi thử thì chưa chắc dùng được.

## 5. Phục hồi

```bash
ls backups/
bash scripts/restore.sh 20261224-020000-daily
bash scripts/deploy.sh
```

Mọi dữ liệu nhập sau bản đó sẽ mất khỏi hệ thống. DB trước khi phục hồi được giữ lại với tên `cmms_before_<ngày giờ>`. Khi chắc chắn không cần nữa thì xoá:

```bash
docker compose exec db psql -U postgres -c 'DROP DATABASE "cmms_before_..."'
```

**Máy chủ hỏng, dựng lại trên máy mới:** làm mục 2 với file `.env` đã cất, chép thư mục sao lưu vào `backups/`, rồi chạy ba lệnh trên.

## 6. Việc định kỳ

| Khi nào | Việc |
|---|---|
| Mỗi tuần | Mở Cấu hình → Trạng thái hệ thống, xem có cảnh báo không |
| Mỗi tháng | `bash scripts/restore-test.sh`; cập nhật hệ điều hành và Docker; `docker image prune` để bỏ image cũ không còn nhãn |
| Mỗi quý | Chạy `scripts/check.sh` trên máy phát triển để tìm thư viện có lỗ hổng, rồi cập nhật |
| Trước khi chứng chỉ hết hạn (nội bộ: 825 ngày) | Chạy lại lệnh tạo chứng chỉ, rồi `docker compose exec nginx nginx -s reload` |

## 7. Khi có sự cố

```bash
docker compose ps                             # dịch vụ nào không "healthy"
docker compose logs --since 1h web            # hoặc nginx, db, scheduler, backup
docker compose restart scheduler
```

| Hiện tượng | Nguyên nhân thường gặp |
|---|---|
| Trang trắng ghi "Bad Request (400)" | Địa chỉ vừa gõ chưa có trong `DJANGO_ALLOWED_HOSTS`. Thêm vào rồi chạy `deploy.sh` |
| "Hệ thống đang tạm ngừng" kéo dài | Lần cập nhật trước dừng giữa chừng: chạy lệnh mà script đã nêu. Không cập nhật gì mà bị: xem `db` và `web` có "healthy" không, đĩa có đầy không (`df -h`). Lùi phiên bản không chữa được trường hợp này |
| nginx khởi động lại liên tục | Bật HTTPS nhưng thiếu file trong `certs/server/` |
| Người dùng báo lỗi 500 | Lấy giờ và đường dẫn, tìm dòng tương ứng trong log `nginx`; chuỗi trong ngoặc vuông là mã yêu cầu, tìm mã đó trong log `web` |
| Đổi `.env` mà không thấy tác dụng | Phải chạy lại `deploy.sh` |

Log không chứa mật khẩu, nội dung form hay từ khoá tìm kiếm. Mỗi dịch vụ giữ tối đa 50 MB log.

**Không chạy** `docker compose down -v` hoặc `docker volume rm`: hai lệnh này xoá dữ liệu.

## 8. Chuyển dữ liệu từ site cũ

Làm một lần, vào DB **trống**, ngay sau Bước 4 của mục 2: chưa tạo Site hay người dùng nào ngoài tài khoản quản trị. Tên tài khoản quản trị phải khác mọi tên đăng nhập ở site cũ. Lệnh nạp từ chối chạy khi đã có tài sản, phiếu, yêu cầu do người dùng tự nhập, hoặc khi họ đã thao tác trên dữ liệu nạp vào. Thư mục `export/` chứa thông tin cá nhân, không đưa lên git hay gửi qua email.

**Bước 1. Xuất**, trên máy có mã nguồn, trong mạng công ty hoặc qua VPN, ngoài giờ làm việc. Người dùng đã ngừng nhập ở site cũ. Cửa sổ trình duyệt mở ra thì tự đăng nhập, chương trình không hỏi mật khẩu.

```bash
agent-browser --session winmain --headed open <địa chỉ site cũ>
python -m scripts.legacy_export
```

Lệnh chỉ đọc. Đứt giữa chừng thì chạy lại, nó đi tiếp. Dòng cuối phải báo số lượng trên site cũ "không đổi". Muốn xuất lần nữa thì thêm `--name <tên thư mục mới>`.

**Bước 2. Nạp**, trên máy chủ, sau khi chép `export/full` sang. Container chạy bằng người dùng số 1000 và ghi hai báo cáo vào chính thư mục này.

```bash
sudo chown -R 1000 export                     # chỉ cần trên Linux
nap="docker compose run --rm -v $PWD/export:/export web python manage.py"
$nap import_legacy /export/full --dry-run     # nạp thử rồi huỷ
$nap import_legacy /export/full
$nap reconcile_legacy /export/full
```

Chỉ nạp một lần, vào DB trống; nạp lần nữa thì lệnh từ chối. Muốn làm lại với lượt xuất mới thì tạo DB trống khác.

Trên Git Bash, đặt `export MSYS_NO_PATHCONV=1` trước. Lỗi giữa chừng thì không có gì được ghi. `import-issues.csv` liệt kê chỗ phải sửa khi nạp; `reconcile-report.md` phải không có mục LỆCH nào. Đọc thêm hai bảng cuối: liên kết bị bỏ và cột không nạp. Lệnh đối chiếu dùng chung bảng ánh xạ với lệnh nạp nên không thấy được cột bị ghép nhầm: mở khoảng 20 bản ghi ở cả hai site để so bằng mắt, có cả luật thời gian và luật thông số. Chỉ đối chiếu trước khi mở cho người dùng: họ bắt đầu nhập thì khác nhau là đúng.

**Bước 3. Mở cho người dùng.**

1. Cấp mật khẩu tạm từng người ở **Quản trị → Người dùng**. Mật khẩu cũ không chuyển sang được.
2. Xem phiếu sắp sinh và luật thông số đang bật: `docker compose exec web python manage.py run_scheduler --once --dry-run` (lệnh này không ghi gì, kể cả khi tự sinh phiếu đang tắt), và soát các dòng "Luật thông số phải tắt" trong `import-issues.csv`.
3. Đồng ý thì bật tự sinh phiếu trong **Cấu hình chung**. Lệnh nạp luôn để nó tắt.
4. Nghiệm thu xong thì xoá `export/` ở cả hai máy.
