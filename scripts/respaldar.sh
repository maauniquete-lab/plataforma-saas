#!/bin/sh
# Respaldo lógico diario, cifrado y fuera de Railway (ADR-0005, DR_PLAN.md).
#   - pg_dump en formato custom con MIGRATION_DATABASE_URL (el superusuario de Railway). Un superusuario no está
#     sujeto a RLS, así que el respaldo incluye a todas las empresas. El rol de la aplicación no podría.
#   - Cifrado con age a una llave pública; la privada NO vive en Railway.
#   - Subida a un bucket S3 compatible de OTRO proveedor (p. ej. Cloudflare R2 o Backblaze B2).
set -eu
: "${MIGRATION_DATABASE_URL:?}" "${RESPALDO_AGE_RECIPIENT:?}" "${RESPALDO_BUCKET:?}" "${RESPALDO_ENDPOINT:?}"
marca=$(date -u +%Y%m%dT%H%M%SZ)
archivo="/tmp/plataforma-${marca}.dump.age"
pg_dump --format=custom --no-owner --no-privileges "$MIGRATION_DATABASE_URL" \
  | age --recipient "$RESPALDO_AGE_RECIPIENT" --output "$archivo"
sha256sum "$archivo" | cut -d' ' -f1 > "${archivo}.sha256"
aws s3 cp "$archivo" "s3://${RESPALDO_BUCKET}/diario/" --endpoint-url "$RESPALDO_ENDPOINT"
aws s3 cp "${archivo}.sha256" "s3://${RESPALDO_BUCKET}/diario/" --endpoint-url "$RESPALDO_ENDPOINT"
rm -f "$archivo" "${archivo}.sha256"
echo "Respaldo ${marca} subido"
