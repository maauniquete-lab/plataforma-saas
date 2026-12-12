#!/bin/sh
# Restauración de prueba (semanal y en simulacros). Nunca apunta a producción.
# Uso: scripts/restaurar_y_verificar.sh respaldo.dump.age llave-privada-age.txt postgres://…/base_de_prueba
set -eu
respaldo="$1"; llave="$2"; destino="$3"
case "$destino" in *prod*) echo "Destino parece producción; me niego." >&2; exit 2;; esac
if [ -f "${respaldo}.sha256" ]; then
  [ "$(sha256sum "$respaldo" | cut -d' ' -f1)" = "$(cat "${respaldo}.sha256")" ] || { echo "Hash del respaldo no coincide" >&2; exit 3; }
fi
age --decrypt --identity "$llave" "$respaldo" \
  | pg_restore --no-owner --no-privileges --clean --if-exists --exit-on-error --dbname "$destino"
inicio=$(date +%s)
DATABASE_URL="$destino" DJANGO_SECRET_KEY=verificacion PIN_HMAC_SECRET=verificacion TOTP_ENCRYPTION_KEY=verificacion SYNC_RSA_PRIVATE_KEY_PEM=verificacion \
  python manage.py verificar_cadenas
echo "Restauración verificada en $(( $(date +%s) - inicio )) s"
