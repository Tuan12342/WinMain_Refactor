#!/bin/bash
# Mỗi ngày một bản, từ giờ BACKUP_AT. Máy tắt qua giờ đó thì sao lưu ngay khi bật lại.
set -uo pipefail
trap 'exit 0' TERM INT
[[ "$BACKUP_AT" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]] || {
  echo "BACKUP_AT phải có dạng 02:00, không phải '$BACKUP_AT'" >&2
  exit 1
}

while true; do
  wait_for=60
  if [[ ! "$(date +%H:%M)" < "$BACKUP_AT" ]] &&
    ! compgen -G "/backups/$(date +%Y%m%d)-*-daily" >/dev/null; then
    # Lỗi thì một giờ sau thử lại, không dồn dập.
    bash /scripts/backup.sh daily || wait_for=3600
  fi
  sleep "$wait_for" &
  wait $!
done
