#!/usr/bin/env bash
# Kiểm tra chung trước khi commit: bash scripts/check.sh
# Các mục độc lập chạy song song, sau đó mới tới pytest. Test trình duyệt chạy riêng bằng service e2e.
set -uo pipefail
cd "$(dirname "$0")/.."

GITLEAKS_IMAGE="ghcr.io/gitleaks/gitleaks:v8.30.1"
# Git Bash trên Windows tự đổi /app thành đường dẫn Windows nếu không tắt.
export MSYS_NO_PATHCONV=1
root="$(pwd -W 2>/dev/null || pwd)"
logs="$(mktemp -d)"
trap 'rm -rf "$logs"' EXIT

names=()
pids=()
start() {
  local name="$1"
  shift
  "$@" >"$logs/$name" 2>&1 &
  names+=("$name")
  pids+=("$!")
}

failed=0
report() {
  if [ "$2" -eq 0 ]; then
    echo "ĐẠT  $1"
  else
    echo "LỖI  $1"
    sed 's/^/     /' "$logs/$1"
    failed=1
  fi
}

# Dựng lại image trước, nếu không các mục dưới kiểm trên thư viện cũ. Không đổi gì thì chỉ mất vài giây.
docker compose build web >"$logs/build" 2>&1 || { report build 1; exit 1; }
docker compose up -d --wait db >"$logs/db" 2>&1 || { report db 1; exit 1; }

in_web=(docker compose run --rm --no-deps -T)
start ruff "${in_web[@]}" web sh -c "ruff check --no-cache . && ruff format --no-cache --check ."
start mypy "${in_web[@]}" web mypy --cache-dir /tmp/mypy
start migrations "${in_web[@]}" web python manage.py makemigrations --check --dry-run
start lockfile "${in_web[@]}" web uv lock --check
start production "${in_web[@]}" -e DJANGO_SETTINGS_MODULE=config.settings.production \
  -e DJANGO_HTTPS=True web python manage.py check --deploy --fail-level WARNING
# CVE-2026-137940 (Pillow): sập khi ImageMath chia cho -1; ứng dụng không dùng ImageMath, chưa có bản vá
# (người dùng chốt 2026-12-24). Có bản Pillow mới thì nâng lên và bỏ ngoại lệ này.
start pip-audit "${in_web[@]}" web pip-audit --progress-spinner off --ignore-vuln CVE-2026-137940
start gitleaks docker run --rm -v "$root:/repo:ro" "$GITLEAKS_IMAGE" \
  dir /repo --config /repo/.gitleaks.toml --redact --no-banner

for i in "${!names[@]}"; do
  wait "${pids[$i]}"
  report "${names[$i]}" "$?"
done

"${in_web[@]}" -e DJANGO_SETTINGS_MODULE=config.settings.test web \
  pytest -n 2 -m "not e2e" -p no:cacheprovider >"$logs/pytest" 2>&1
report pytest "$?"

echo "Chưa gồm test trình duyệt: docker compose --profile e2e run --rm e2e pytest -m e2e"
exit "$failed"
