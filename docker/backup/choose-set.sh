# Nạp bằng `source`. Đặt biến `chosen` là thư mục của bản sao lưu, sau khi kiểm mã SHA-256.
name="${1:-}"
if [ -z "$name" ]; then
  name="$(find /backups -maxdepth 1 -type d -name '[0-9]*' -printf '%f\n' | sort | tail -1)"
fi
chosen="/backups/$name"
if [ -z "$name" ] || [ ! -f "$chosen/SHA256SUMS" ]; then
  echo "Không có bản sao lưu '$name'. Các bản đang có:" >&2
  find /backups -maxdepth 1 -type d -name '[0-9]*' -printf '  %f\n' | sort >&2
  exit 1
fi
echo "Bản sao lưu: $name"
(cd "$chosen" && sha256sum --quiet -c SHA256SUMS)
