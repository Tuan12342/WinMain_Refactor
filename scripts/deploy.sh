#!/usr/bin/env bash
# Cài lần đầu hoặc cập nhật lên mã nguồn đang có trong thư mục này: bash scripts/deploy.sh
set -euo pipefail
source "$(dirname "$0")/production.sh"

export APP_VERSION
APP_VERSION="$(git describe --always --dirty --tags 2>/dev/null || date +%Y%m%d-%H%M)"

stage="chuẩn bị"
installed=""
explain() {
  local code=$?
  [ "$code" -eq 0 ] && return
  echo >&2
  echo "CẬP NHẬT LỖI ở bước: $stage" >&2
  if [ "$stage" = "chuẩn bị" ]; then
    echo "Chưa đổi gì: hệ thống vẫn như trước khi chạy lệnh này." >&2
  elif [ -z "$installed" ]; then
    echo "Đây là lần cài đầu, chưa có dữ liệu. Sửa lỗi rồi chạy lại scripts/deploy.sh" >&2
  elif [ "$stage" = "cập nhật cơ sở dữ liệu" ]; then
    echo "Trang bảo trì vẫn bật. DB có thể đã đổi một phần, nên phục hồi rồi quay lại bản cũ:
  bash scripts/restore.sh $(cat "$PENDING")
  bash scripts/rollback.sh" >&2
  else
    echo "Quay lại bản cũ, không cần phục hồi DB:
  bash scripts/rollback.sh" >&2
  fi
}
trap explain EXIT

# Làm trước mọi thứ hỏng được mà chưa cần dừng hệ thống.
say "Dựng image $APP_VERSION"
compose build --pull web
compose pull --quiet db nginx
compose run --rm --no-deps -T nginx sh /etc/nginx/cmms/start.sh test
compose up -d --no-recreate --wait db
installed="$(compose exec -T db sh -c \
  'psql -U postgres -d "$APP_DB_NAME" -tAc "SELECT to_regclass('"'django_migrations'"')"')"

stage="sao lưu"
if [ -n "$installed" ]; then
  say "Bật trang bảo trì, dừng ghi dữ liệu"
  maintenance_on
  compose stop scheduler web
  if [ -s "$PENDING" ]; then
    # Lần trước dừng giữa chừng: DB lúc này có thể đã đổi một phần, chụp lại thì mất bản sạch.
    say "Dùng bản sao lưu của lần cập nhật dở trước đó: $(cat "$PENDING")"
  else
    say "Sao lưu trước khi đổi"
    output="$(compose run --rm -T backup bash /scripts/backup.sh deploy)"
    echo "$output"
    sed -n 's/^Đã sao lưu \([0-9a-z-]*\) .*/\1/p' <<<"$output" >"$PENDING"
    [ -s "$PENDING" ]
  fi
fi

stage="cập nhật cơ sở dữ liệu"
say "Cập nhật cơ sở dữ liệu"
compose up -d --wait db
compose run --rm -T web python manage.py migrate --noinput

stage="khởi động"
compose run --rm -T web python manage.py sync_roles
compose run --rm -T web python manage.py check --deploy
say "Khởi động"
open_site

# Chỉ bản đã chạy được mới thành chỗ để quay về.
if [ -n "$(image_id good)" ] && [ "$(image_id good)" != "$(image_id runtime)" ]; then
  docker tag "$IMAGE:good" "$IMAGE:previous"
fi
docker tag "$IMAGE:runtime" "$IMAGE:good"
say "Xong. Phiên bản $APP_VERSION đang chạy."
