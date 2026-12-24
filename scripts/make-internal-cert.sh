#!/usr/bin/env bash
# Tạo chứng chỉ nội bộ: bash scripts/make-internal-cert.sh cmms.noibo.local 192.168.1.10
# Cài certs/ca/ca.crt lên từng máy người dùng một lần. Chạy lại để gia hạn thì không phải cài lại.
set -euo pipefail
[ $# -gt 0 ] || { echo "Nêu tên miền và IP người dùng sẽ gõ vào trình duyệt." >&2; exit 1; }
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1
umask 077
mkdir -p certs/ca certs/server

if [ ! -f certs/ca/ca.key ]; then
  openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 3650 -subj "/CN=WinMain CMMS noi bo" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -keyout certs/ca/ca.key -out certs/ca/ca.crt
fi

names=""
for item in "$@"; do
  if [[ "$item" =~ ^[0-9.]+$ ]]; then kind=IP; else kind=DNS; fi
  names="$names${names:+,}$kind:$item"
done
work="$(mktemp -d certs/tmp.XXXXXX)"
trap 'rm -rf "$work"' EXIT
printf 'subjectAltName=%s\nextendedKeyUsage=serverAuth\nbasicConstraints=CA:FALSE\n' "$names" >"$work/ext"
openssl req -new -newkey rsa:2048 -nodes -subj "/CN=$1" -keyout "$work/privkey.pem" -out "$work/csr"
# 825 ngày là hạn dài nhất mà trình duyệt trên máy Apple chấp nhận.
openssl x509 -req -sha256 -days 825 -in "$work/csr" -extfile "$work/ext" \
  -CA certs/ca/ca.crt -CAkey certs/ca/ca.key -CAcreateserial -out "$work/fullchain.pem"
mv "$work/privkey.pem" "$work/fullchain.pem" certs/server/
chmod 644 certs/ca/ca.crt
echo "Xong. Chứng chỉ ở certs/server, hạn 825 ngày. Cài certs/ca/ca.crt lên máy người dùng."
