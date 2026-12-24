#!/bin/bash
# Phục hồi thật. Nạp vào một DB mới rồi mới đổi tên, nên hỏng giữa chừng thì DB đang có còn nguyên.
# Gọi qua scripts/restore.sh, vì phải dừng web trước.
set -euo pipefail
source /scripts/choose-set.sh

old="${APP_DB_NAME}_before_$(date +%Y%m%d_%H%M%S)"
export PGOPTIONS="-c client_min_messages=warning"
run() { psql -X -q -v ON_ERROR_STOP=1 -v db="$APP_DB_NAME" -v fresh="${APP_DB_NAME}_restoring" \
  -v old="$old" -v owner="$APP_DB_USER" -d postgres; }

run <<'SQL'
DROP DATABASE IF EXISTS :"fresh" WITH (FORCE);
CREATE DATABASE :"fresh" OWNER :"owner";
REVOKE ALL ON DATABASE :"fresh" FROM PUBLIC;
SQL
pg_restore --exit-on-error --no-owner --role="$APP_DB_USER" -d "${APP_DB_NAME}_restoring" "$chosen/db.dump"
psql -X -At -F ' ' -v ON_ERROR_STOP=1 -d "${APP_DB_NAME}_restoring" -f /scripts/row-counts.sql |
  diff "$chosen/row-counts.txt" - || { echo "LỖI: số dòng không khớp, DB đang dùng chưa bị đổi" >&2; exit 1; }

# File chỉ thêm và ghi đè, không xoá: file thừa vô hại.
tar -C /data/media -xpf "$chosen/media.tar"

run <<'SQL'
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = :'db' \g /dev/null
BEGIN;
ALTER DATABASE :"db" RENAME TO :"old";
ALTER DATABASE :"fresh" RENAME TO :"db";
COMMIT;
SQL
echo "Đã phục hồi $(basename "$chosen"). DB trước đó được giữ lại với tên $old."
