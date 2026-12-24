#!/usr/bin/env bash
# Phục hồi thử bản sao lưu mới nhất (hoặc bản được nêu tên) vào một DB tạm; không đụng DB thật.
# Nên chạy mỗi tháng một lần: bash scripts/restore-test.sh [tên bản]
set -euo pipefail
source "$(dirname "$0")/production.sh"
compose run --rm -T restore-test "$@"
