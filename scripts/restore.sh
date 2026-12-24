#!/usr/bin/env bash
# Phục hồi DB và file từ một bản sao lưu: bash scripts/restore.sh 20261224-020000-daily
# MẤT mọi dữ liệu nhập sau bản đó. Chỉ dùng khi migrate hỏng và chưa mở lại, hoặc khi DB đã hỏng.
set -euo pipefail
source "$(dirname "$0")/production.sh"

name="${1:-}"
[ -n "$name" ] || { echo "Dùng: bash scripts/restore.sh <tên bản sao lưu>" >&2; exit 1; }
say "Kiểm bản sao lưu"
compose run --rm --no-deps -T --entrypoint bash restore -c \
  'source /scripts/choose-set.sh "$1"' _ "$name" </dev/null

echo "Dữ liệu nhập sau bản $name sẽ mất khỏi hệ thống."
read -r -p "Gõ lại tên bản sao lưu để xác nhận: " answer
[ "$answer" = "$name" ] || { echo "Không khớp, chưa làm gì." >&2; exit 1; }

explain() {
  local code=$?
  [ "$code" -eq 0 ] && return
  echo "PHỤC HỒI LỖI. Cơ sở dữ liệu vẫn như trước khi chạy lệnh này, trang bảo trì vẫn bật." >&2
  if [ -s "$PENDING" ]; then
    echo "DB đang ở giữa một lần cập nhật dở: sửa lỗi rồi phục hồi lại, chưa mở hệ thống." >&2
  else
    echo "Mở lại hệ thống: bash scripts/rollback.sh" >&2
  fi
}
trap explain EXIT

say "Bật trang bảo trì, dừng ghi dữ liệu"
maintenance_on
compose stop scheduler web backup
compose run --rm -T restore "$name"
rm -f "$PENDING"

echo "Trang bảo trì vẫn bật. Bước tiếp theo:
  - Vừa cập nhật lỗi: bash scripts/rollback.sh
  - Dựng lại máy chủ, hoặc giữ phiên bản hiện tại: bash scripts/deploy.sh"
