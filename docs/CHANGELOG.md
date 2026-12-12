# Registro Maestro de Cambios

Una entrada por cambio, la más reciente primero (§120).

| Id | Fecha | Versión | Origen | Función | BD | Pruebas | Documentación | Impacto | Sincronización | Titularidad |
|---|---|---|---|---|---|---|---|---|---|---|
| CMB-0003 | 2026-12-12 | App 0.2.0 · Core 0.1.0 | SaaS | Trabajadores, PIN (Argon2id + HMAC por empresa), instalaciones, espera progresiva, bitácora de intentos | checador 0001 (RLS, solo inserción en intentos) | 18 pruebas nuevas | SECURITY | Ninguno en producción | Pendiente hacia POLARUS (reglas de PIN) | Desarrollado en SaaS |
| CMB-0002 | 2026-12-12 | App 0.1.0 · Core 0.1.0 | SaaS | Base Django, empresas, membresías, centros, RLS forzada, CI | identidad 0001, organizacion 0001 (RLS) | 17 pruebas de aislamiento y acceso cruzado | MULTITENANCY | Ninguno en producción | No aplica | Desarrollado en SaaS |
| CMB-0001 | 2026-12-12 | App 0.0.0 · Core 0.1.0 | SaaS | Fase 0: ADRs, agentes, contrato del núcleo, documentos esqueleto | Ninguna | 8 vectores de contrato (sin implementación aún) | Todos los de `docs/` | Ninguno en producción | No aplica todavía | Desarrollado en SaaS |
