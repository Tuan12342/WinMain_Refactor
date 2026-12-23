#!/bin/bash
# Chạy một lần khi tạo DB mới: ứng dụng dùng tài khoản riêng, không dùng superuser.
set -euo pipefail

createdb_flag="NOCREATEDB"
if [ "${APP_DB_CREATEDB:-0}" = "1" ]; then createdb_flag="CREATEDB"; fi

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" \
  -v app_user="$APP_DB_USER" -v app_password="$APP_DB_PASSWORD" -v app_db="$APP_DB_NAME" <<SQL
CREATE ROLE :"app_user" LOGIN NOSUPERUSER NOCREATEROLE ${createdb_flag} PASSWORD :'app_password';
CREATE DATABASE :"app_db" OWNER :"app_user";
REVOKE ALL ON DATABASE :"app_db" FROM PUBLIC;
SQL
