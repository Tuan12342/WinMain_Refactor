#!/bin/bash
# Sao lưu một lần: backup.sh [daily|deploy|manual]
# Mỗi bản là một thư mục: db.dump, media.tar, row-counts.txt, SHA256SUMS.
set -euo pipefail
umask 077
label="${1:-manual}"
[[ "$label" =~ ^[a-z]+$ ]] || { echo "Loại sao lưu chỉ gồm chữ thường: $label" >&2; exit 1; }

# File trạng thái để web đọc (apps/operations/backups.py), nên không theo umask ở trên.
write_status() {
  printf '%s\n' "$2" >"/status/.$1"
  chmod 644 "/status/.$1"
  mv "/status/.$1" "/status/$1"
}

step="chuẩn bị"
finish() {
  local code=$?
  [ "$code" -eq 0 ] && return
  echo "SAO LƯU LỖI ở bước: $step" >&2
  write_status failure.json "{\"at\": \"$(date -Iseconds)\", \"step\": \"$step\"}"
}
trap finish EXIT

exec 9>/backups/.lock
flock -w 3600 9
# Đang giữ khoá nên bản dở dang nào còn đây cũng là của lần chạy đã chết.
rm -rf /backups/.partial-*

# Thiếu chỗ thì dừng trước khi ghi: thư mục này có thể nằm chung ổ với cơ sở dữ liệu.
step="kiểm tra chỗ trống"
media_size="$(du -sb /data/media | cut -f1)"
database_size="$(psql -X -At -v ON_ERROR_STOP=1 -c 'SELECT pg_database_size(current_database())')"
available="$(df -B1 --output=avail /backups | tail -1)"
if [ "$available" -lt $((media_size + database_size + 1024 * 1024 * 1024)) ]; then
  echo "Ổ chứa bản sao lưu chỉ còn $((available / 1024 / 1024)) MB, không đủ cho một bản nữa." >&2
  exit 1
fi

name="$(date +%Y%m%d-%H%M%S)-$label"
partial="/backups/.partial-$name"
mkdir "$partial"

step="xuất cơ sở dữ liệu"
TARGET="$partial" psql -X -q -At -F ' ' -f /scripts/snapshot.sql

step="chép file đính kèm"
# Mã 1: có file vừa thêm hoặc xoá trong lúc đọc. Từ 2 trở lên mới là lỗi.
tar -C /data/media -cf "$partial/media.tar" . || [ $? -eq 1 ]
tar -tf "$partial/media.tar" >/dev/null

step="ghi mã kiểm tra"
(cd "$partial" && sha256sum db.dump media.tar row-counts.txt >SHA256SUMS)
sync
mv "$partial" "/backups/$name"

step="dọn bản cũ"
bash /scripts/prune.sh /backups

copy=unset
if [ -n "${BACKUP_COPY_DIR:-}" ]; then
  if bash /scripts/copy.sh /backups /backup-copy; then copy=ok; else copy=failed; fi
fi

step="ghi trạng thái"
size="$(du -sb "/backups/$name" | cut -f1)"
read -r total free < <(df -B1 --output=size,avail /backups | tail -1)
write_status success.json "{\"at\": \"$(date -Iseconds)\", \"name\": \"$name\", \"size\": $size, \"total\": $total, \"free\": $free, \"copy\": \"$copy\"}"
rm -f /status/failure.json
echo "Đã sao lưu $name ($size byte). Nơi thứ hai: $copy."
