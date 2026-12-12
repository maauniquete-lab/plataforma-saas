# syntax=docker/dockerfile:1
# Imagen única para Railway (ADR-0005). Etapa 1 compila la PWA; etapa 2 corre Django con gunicorn.

ARG IMAGEN_NODE=node:22-slim
ARG IMAGEN_PYTHON=python:3.13-slim

FROM ${IMAGEN_NODE} AS pwa
WORKDIR /src/pwa
COPY pwa/package.json pwa/package-lock.json ./
RUN npm ci
COPY pwa/ ./
RUN npm run typecheck && npx vite build

FROM ${IMAGEN_PYTHON}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 plataforma
WORKDIR /app
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY --chown=plataforma:plataforma . .
COPY --from=pwa --chown=plataforma:plataforma /src/web/checar ./web/checar
# collectstatic no necesita secretos reales; los valores de compilación no llegan a la imagen final en ejecución.
RUN DJANGO_SECRET_KEY=compilacion PIN_HMAC_SECRET=compilacion TOTP_ENCRYPTION_KEY=compilacion SYNC_RSA_PRIVATE_KEY_PEM=compilacion \
    python manage.py collectstatic --noinput
USER plataforma
EXPOSE 8000
CMD ["sh", "scripts/iniciar.sh"]
