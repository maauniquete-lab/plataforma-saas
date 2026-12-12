# ADR-0001 · Stack de aplicación

- Estado: **Aprobada** por el propietario el 2026-12-12 (Informe de Auditoría Inicial, decisión S1).
- Alternativas descartadas: ver sección S del informe.

## Contexto
Se necesita una PWA que funcione offline en iPhone, Android, tabletas y escritorio, sobre PostgreSQL en Railway, compatible con el núcleo de POLARUS (Django).

## Decisión
Python 3.13 + Django 5.2 LTS + PostgreSQL 17. Panel administrativo con plantillas Django + HTMX. App de checar (kiosco y personal) como PWA en TypeScript con Vite, service worker, IndexedDB y Web Crypto. Cola de trabajos sobre PostgreSQL en un servicio worker (sin Redis). PDFs con WeasyPrint. Landing estática (Astro) en servicio aparte.

## Consecuencias
Un solo lenguaje de backend y patrones comunes con POLARUS. El panel no será SPA. Solo dependencias con licencias permisivas (MIT, BSD, Apache 2.0, PSF).
