#!/bin/bash
# Dọn một thư mục sao lưu: giữ 14 bản ngày mới nhất; trong các bản ngày cũ hơn giữ bản cuối của
# mỗi tuần, tối đa 8 tuần; giữ 5 bản mới nhất của mỗi loại khác (trước khi cập nhật, chạy tay).
set -euo pipefail
folder="$1"
keep_daily=14
keep_weekly=8
keep_other=5

declare -A weeks=() others=()
daily=0
while IFS= read -r name; do
  label="${name:16}"
  if [ "$label" = daily ]; then
    daily=$((daily + 1))
    [ "$daily" -le "$keep_daily" ] && continue
    week="$(date -d "${name:0:8}" +%G-%V)"
    if [ -z "${weeks[$week]:-}" ] && [ "${#weeks[@]}" -lt "$keep_weekly" ]; then
      weeks[$week]=1
      continue
    fi
  else
    others[$label]=$((${others[$label]:-0} + 1))
    [ "${others[$label]}" -le "$keep_other" ] && continue
  fi
  echo "Xoá bản cũ $name"
  rm -rf "${folder:?}/$name"
done < <(find "$folder" -maxdepth 1 -type d -regextype posix-extended \
  -regex '.*/[0-9]{8}-[0-9]{6}-[a-z]+' -printf '%f\n' | sort -r)
