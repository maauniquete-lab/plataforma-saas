#!/bin/sh
# Pre-despliegue: migra con el rol dueño del esquema (MIGRATION_DATABASE_URL) y vuelve a otorgar permisos al rol
# de la aplicación, que no es dueño, ni SUPERUSER, ni BYPASSRLS (MULTITENANCY.md).
set -eu
: "${MIGRATION_DATABASE_URL:?Falta MIGRATION_DATABASE_URL}"
: "${APP_DB_ROLE:=app}"
# Si APP_DB_PASSWORD existe, crea o ajusta el rol de la aplicación (primer despliegue o rotación de clave).
if [ -n "${APP_DB_PASSWORD:-}" ]; then
  psql "$MIGRATION_DATABASE_URL" -q -v ON_ERROR_STOP=1 -v rol="$APP_DB_ROLE" -v clave="$APP_DB_PASSWORD" \
    -f scripts/sql/rol_app.sql >/dev/null
fi
DATABASE_URL="$MIGRATION_DATABASE_URL" python manage.py migrate --noinput
psql "$MIGRATION_DATABASE_URL" -v ON_ERROR_STOP=1 -v rol="$APP_DB_ROLE" -f scripts/sql/permisos_app.sql
# Alta de la empresa inicial si ASTRO_* existen (idempotente). Corre con el rol de la aplicación.
python manage.py crear_empresa_inicial
