# Nạp bằng `source` từ các script chạy trên máy chủ. Không chạy trực tiếp.
cd "$(dirname "${BASH_SOURCE[0]}")/.."
# Git Bash trên Windows tự đổi /scripts thành đường dẫn Windows nếu không tắt.
export MSYS_NO_PATHCONV=1
IMAGE=winmain-cmms
# Tên bản sao lưu chụp trước lần cập nhật đang dở. Mở lại hệ thống hoặc phục hồi xong thì xoá.
PENDING=.deploy-backup

[ -f .env ] || { echo "Thiếu .env. Xem docs/deployment-guide.md" >&2; exit 1; }

compose() { docker compose -f compose.yaml -f compose.prod.yaml "$@"; }
say() { echo "==> $*"; }

# </dev/null: `compose run` đọc hết stdin, nuốt mất câu trả lời cho `read` ở sau.
in_nginx() { compose run --rm --no-deps -T --entrypoint "$1" nginx "${@:2}" </dev/null; }
maintenance_on() { in_nginx touch /var/lib/cmms/maintenance; }
maintenance_off() { in_nginx rm -f /var/lib/cmms/maintenance; }
is_maintenance() { in_nginx test -f /var/lib/cmms/maintenance; }

image_id() { docker image inspect --format '{{.Id}}' "$IMAGE:$1" 2>/dev/null || true; }

# Bật mọi thứ bằng image :runtime, chờ web khoẻ rồi mới mở cho người dùng.
# --force-recreate: cấu hình nginx và script sao lưu là file gắn vào, đổi nội dung thì Compose không biết.
open_site() {
  compose up -d --no-build --wait --force-recreate web nginx
  maintenance_off
  rm -f "$PENDING"
  compose up -d --no-build --force-recreate --no-deps scheduler backup
}
