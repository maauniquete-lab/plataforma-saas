#!/bin/sh
# Arranque del servicio web. Las migraciones NO corren aquí: corren en preDeploy con el rol dueño (ver railway.json).
set -eu
exec gunicorn config.wsgi:application \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --threads "${GUNICORN_THREADS:-4}" \
  --timeout 30 \
  --access-logfile - \
  --forwarded-allow-ips "*"
