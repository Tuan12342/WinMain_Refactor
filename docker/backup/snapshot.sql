-- Đếm dòng và pg_dump cùng nhìn một ảnh chụp, nên số dòng luôn khớp dù người dùng đang nhập.
\set ON_ERROR_STOP on
\getenv target TARGET
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT pg_export_snapshot() AS snapshot \gset
\setenv SNAPSHOT :snapshot
\! pg_dump --format=custom --snapshot="$SNAPSHOT" --file="$TARGET/db.dump"
\if :SHELL_ERROR
  DO $$ BEGIN RAISE EXCEPTION 'pg_dump bị lỗi'; END $$;
\endif
\o :target/row-counts.txt
\ir row-counts.sql
\o
COMMIT;
