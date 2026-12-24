#!/bin/bash
# Phục hồi thử: dựng một PostgreSQL tạm trong chính container này, nạp bản sao lưu, so số dòng
# và kiểm mọi file DB trỏ tới đều có trong media.tar. Thoát 0 là bản sao lưu dùng được.
set -euo pipefail
source /scripts/choose-set.sh

work=/tmp/restore-test
export PGHOST="$work" PGUSER=postgres
install -d -o postgres "$work"
gosu postgres initdb -D "$work/data" --auth=trust >/dev/null
gosu postgres pg_ctl -D "$work/data" -w -s -l "$work/log" \
  -o "-c listen_addresses='' -c unix_socket_directories=$work -c fsync=off" start

createdb restore_test
pg_restore --exit-on-error --no-owner --no-privileges -d restore_test "$chosen/db.dump"
psql -X -At -F ' ' -v ON_ERROR_STOP=1 -d restore_test -f /scripts/row-counts.sql >"$work/row-counts.txt"
if ! diff "$chosen/row-counts.txt" "$work/row-counts.txt"; then
  echo "LỖI: số dòng không khớp (trái: lúc sao lưu, phải: sau phục hồi)" >&2
  exit 1
fi

mkdir "$work/media"
tar -C "$work/media" --no-same-owner -xf "$chosen/media.tar"
psql -X -At -v ON_ERROR_STOP=1 -d restore_test -f /scripts/referenced-files.sql >"$work/files.txt"
missing=0
while IFS= read -r file; do
  [ -f "$work/media/$file" ] && continue
  echo "Thiếu file: $file" >&2
  missing=$((missing + 1))
done <"$work/files.txt"
[ "$missing" -eq 0 ] || { echo "LỖI: thiếu $missing file" >&2; exit 1; }

echo "ĐẠT: $(wc -l <"$work/row-counts.txt") bảng, $(awk '{n += $2} END {print n}' "$work/row-counts.txt") dòng khớp;" \
  "$(wc -l <"$work/files.txt") file đủ."
