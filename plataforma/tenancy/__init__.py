"""Aislamiento multiempresa (ADR-0001, docs/MULTITENANCY.md).

Dos capas independientes:
1. Aplicación: `EmpresaManager` filtra por la empresa activa y falla si no hay una.
2. Base de datos: políticas RLS de PostgreSQL leen `app.empresa_id`, fijado con `set_config(..., true)`
   dentro de la transacción de cada petición. Aunque un query olvide filtrar, la base no devuelve filas ajenas.

La empresa activa sale SIEMPRE de la sesión del servidor validada contra las membresías, nunca de un parámetro
enviado por el navegador (§98).
"""
