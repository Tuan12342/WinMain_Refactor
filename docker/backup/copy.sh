#!/bin/bash
# Chép các bản sao lưu mà nơi thứ hai còn thiếu: copy.sh /backups /backup-copy
# Lần trước chép lỗi thì lần này chép bù. Thoát 1 nếu còn bản nào chưa chép được.
set -uo pipefail
source_dir="$1"
target_dir="$2"
here="$(dirname "$0")"

# Ổ mạng rớt thì Docker vẫn cho ghi vào thư mục rỗng trên máy chủ; file này chứng tỏ đúng ổ.
[ -f "$target_dir/.cmms-backup-target" ] || {
  echo "Nơi thứ hai không có file .cmms-backup-target: chưa gắn ổ?" >&2
  exit 1
}
rm -rf "$target_dir"/.partial-*
# Dọn trước khi chép: ổ đầy thì có chỗ cho bản mới.
bash "$here/prune.sh" "$target_dir" || exit 1

failed=0
# Mới nhất trước, và một bản hỏng không chặn các bản khác.
while IFS= read -r name; do
  [ -d "$target_dir/$name" ] && continue
  partial="$target_dir/.partial-$name"
  if cp -r "$source_dir/$name" "$partial" && (cd "$partial" && sha256sum --quiet -c SHA256SUMS) &&
    mv "$partial" "$target_dir/$name"; then
    continue
  fi
  echo "Không chép được bản $name" >&2
  rm -rf "$partial"
  failed=1
done < <(find "$source_dir" -maxdepth 1 -type d -regextype posix-extended \
  -regex '.*/[0-9]{8}-[0-9]{6}-[a-z]+' -printf '%f\n' | sort -r)
exit "$failed"
