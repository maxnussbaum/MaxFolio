#!/usr/bin/env bash
set -euo pipefail

# ADR 010: Least-privilege PostgreSQL role separation for MaxFolio Compose stack.
# Executed once by the official Postgres entrypoint on fresh volume initialization.

: "${MIGRATE_DB_PASSWORD:?MIGRATE_DB_PASSWORD must be set and non-empty}"
: "${APP_DB_PASSWORD:?APP_DB_PASSWORD must be set and non-empty}"
: "${TEMPORAL_DB_PASSWORD:?TEMPORAL_DB_PASSWORD must be set and non-empty}"

if [ "$MIGRATE_DB_PASSWORD" = "$APP_DB_PASSWORD" ] || \
   [ "$MIGRATE_DB_PASSWORD" = "$TEMPORAL_DB_PASSWORD" ] || \
   [ "$APP_DB_PASSWORD" = "$TEMPORAL_DB_PASSWORD" ]; then
  echo "error: MIGRATE_DB_PASSWORD, APP_DB_PASSWORD, and TEMPORAL_DB_PASSWORD must be distinct" >&2
  exit 1
fi

PG_ADMIN_USER="${POSTGRES_USER:-postgres}"
PG_TARGET_DB="${POSTGRES_DB:-maxfolio}"

psql -v ON_ERROR_STOP=1 \
  --username "$PG_ADMIN_USER" \
  --dbname "$PG_TARGET_DB" \
  -v target_db="$PG_TARGET_DB" \
  -v mig_pw="$MIGRATE_DB_PASSWORD" \
  -v app_pw="$APP_DB_PASSWORD" \
  -v tmp_pw="$TEMPORAL_DB_PASSWORD" <<'EOSQL'
CREATE ROLE maxfolio_migrate WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'mig_pw';
CREATE ROLE maxfolio_app WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_pw';
CREATE ROLE maxfolio_temporal WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'tmp_pw';

SELECT 'CREATE DATABASE temporal OWNER maxfolio_temporal'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'temporal')\gexec

SELECT 'CREATE DATABASE temporal_visibility OWNER maxfolio_temporal'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'temporal_visibility')\gexec

REVOKE ALL ON DATABASE :"target_db" FROM PUBLIC;
REVOKE ALL ON DATABASE :"target_db" FROM maxfolio_temporal;
GRANT CONNECT ON DATABASE :"target_db" TO maxfolio_migrate;
GRANT CONNECT ON DATABASE :"target_db" TO maxfolio_app;

REVOKE ALL ON DATABASE temporal FROM PUBLIC;
REVOKE ALL ON DATABASE temporal_visibility FROM PUBLIC;
GRANT ALL PRIVILEGES ON DATABASE temporal TO maxfolio_temporal;
GRANT ALL PRIVILEGES ON DATABASE temporal_visibility TO maxfolio_temporal;

ALTER SCHEMA public OWNER TO maxfolio_migrate;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO maxfolio_migrate;
GRANT USAGE ON SCHEMA public TO maxfolio_app;

GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO maxfolio_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO maxfolio_app;

ALTER DEFAULT PRIVILEGES FOR ROLE maxfolio_migrate IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO maxfolio_app;
ALTER DEFAULT PRIVILEGES FOR ROLE maxfolio_migrate IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO maxfolio_app;
EOSQL
