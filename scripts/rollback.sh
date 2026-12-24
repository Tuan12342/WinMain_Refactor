#!/usr/bin/env bash
# Quay lại image chạy được gần nhất, giữ nguyên DB: bash scripts/rollback.sh
# Cập nhật dở dang: về bản đang dùng trước đó. Đã cập nhật xong mà phát hiện lỗi: về bản trước nữa.
set -euo pipefail
source "$(dirname "$0")/production.sh"

if is_maintenance || [ "$(image_id runtime)" != "$(image_id good)" ]; then
  target=good
else
  target=previous
fi
[ -n "$(image_id "$target")" ] || {
  echo "Không có bản cũ để quay lại. Sửa lỗi rồi chạy lại scripts/deploy.sh" >&2
  exit 1
}
if [ "$target" = previous ]; then
  # Web sập vì DB hay hết đĩa cũng dễ khiến người ta chạy lệnh này; lùi phiên bản không chữa được.
  echo "Không có lần cập nhật nào dở dang. Lệnh này sẽ lùi về phiên bản cũ hơn."
  read -r -p "Gõ LUI để tiếp tục: " answer
  [ "$answer" = LUI ] || { echo "Chưa làm gì." >&2; exit 1; }
fi

say "Quay lại image $target"
docker tag "$IMAGE:$target" "$IMAGE:runtime"
open_site
# Đổi nhãn sau cùng: bản cũ cũng không chạy được thì bản vừa rời đi vẫn còn nhãn "good".
docker tag "$IMAGE:runtime" "$IMAGE:good"
say "Xong. Phiên bản $(compose exec -T web printenv APP_VERSION) đang chạy."
