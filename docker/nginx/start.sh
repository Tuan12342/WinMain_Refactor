#!/bin/sh
# Chọn HTTP hay HTTPS theo DJANGO_HTTPS, cùng một biến với ứng dụng.
# `start.sh test` chỉ kiểm cấu hình; scripts/deploy.sh gọi trước khi dừng hệ thống.
set -eu
here=/etc/nginx/cmms
# Cùng các giá trị mà django-environ hiểu là đúng.
case "$(echo "${DJANGO_HTTPS:-False}" | tr "[:upper:]" "[:lower:]")" in
  true | on | ok | y | yes | 1)
    if [ ! -s /etc/nginx/certs/fullchain.pem ] || [ ! -s /etc/nginx/certs/privkey.pem ]; then
      echo "DJANGO_HTTPS bật nhưng thiếu certs/server/fullchain.pem hoặc privkey.pem" >&2
      exit 1
    fi
    envsubst '$HTTPS_PORT' <"$here/https.conf.template" >/etc/nginx/conf.d/default.conf
    ;;
  *) cp "$here/http.conf" /etc/nginx/conf.d/default.conf ;;
esac
[ "${1:-}" = test ] && exec nginx -t -q
exec nginx -g 'daemon off;'
