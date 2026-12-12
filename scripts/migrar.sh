#!/bin/sh
# Pre-despliegue: migra con el rol dueño del esquema (MIGRATION_DATABASE_URL) y vuelve a otorgar permisos al rol
# de la aplicación, que no es dueño, ni SUPERUSER, ni BYPASSRLS (MULTITENANCY.md).
set -eu
: "${MIGRATION_DATABASE_URL:?Falta MIGRATION_DATABASE_URL}"
: "${APP_DB_ROLE:=app}"
DATABASE_URL="$MIGRATION_DATABASE_URL" python manage.py migrate --noinput
psql "$MIGRATION_DATABASE_URL" -v ON_ERROR_STOP=1 -v rol="$APP_DB_ROLE" -f scripts/sql/permisos_app.sql
