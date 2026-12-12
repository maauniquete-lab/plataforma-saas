# Registro Maestro de Cambios

Una entrada por cambio, la más reciente primero (§120).

| Id | Fecha | Versión | Origen | Función | BD | Pruebas | Documentación | Impacto | Sincronización | Titularidad |
|---|---|---|---|---|---|---|---|---|---|---|
| CMB-0006 | 2026-12-12 | App 0.5.0 · Core 0.2.0 | SaaS | API de checar: activación de instalaciones, identificar, checar en línea, sincronizar sin conexión con firma ECDSA y PIN cifrado RSA-OAEP; horarios | checador 0003 (RLS) | 14 pruebas de API | SECURITY | Ninguno en producción | Pendiente hacia POLARUS (modo sin conexión) | Desarrollado en SaaS |
| CMB-0005 | 2026-12-12 | App 0.4.0 · Core 0.2.0 | SaaS | Motor de jornada puro que pasa los 8 vectores; pantalla secuencial; reglas de omisión, evento faltante, retardo y salida anticipada | Ninguna | 8 vectores + 300 casos generados con Hypothesis | CHECADOR_CORE_CONTRACT | Ninguno en producción | Pendiente hacia POLARUS (CORE-0.2.0) | Desarrollado en SaaS |
| CMB-0004 | 2026-12-12 | App 0.3.0 · Core 0.1.1 | SaaS | Checadas de solo inserción, idempotencia por id del cliente, folio por empresa, cadena de hashes, marcas de desfase; corrige la regla 10 del contrato (hora oficial sin conexión) | checador 0002 (RLS, solo inserción) | 13 pruebas nuevas | CHECADOR_CORE_CONTRACT | Ninguno en producción | Pendiente hacia POLARUS (CORE-0.1.1) | Desarrollado en SaaS |
| CMB-0003 | 2026-12-12 | App 0.2.0 · Core 0.1.0 | SaaS | Trabajadores, PIN (Argon2id + HMAC por empresa), instalaciones, espera progresiva, bitácora de intentos | checador 0001 (RLS, solo inserción en intentos) | 18 pruebas nuevas | SECURITY | Ninguno en producción | Pendiente hacia POLARUS (reglas de PIN) | Desarrollado en SaaS |
| CMB-0002 | 2026-12-12 | App 0.1.0 · Core 0.1.0 | SaaS | Base Django, empresas, membresías, centros, RLS forzada, CI | identidad 0001, organizacion 0001 (RLS) | 17 pruebas de aislamiento y acceso cruzado | MULTITENANCY | Ninguno en producción | No aplica | Desarrollado en SaaS |
| CMB-0001 | 2026-12-12 | App 0.0.0 · Core 0.1.0 | SaaS | Fase 0: ADRs, agentes, contrato del núcleo, documentos esqueleto | Ninguna | 8 vectores de contrato (sin implementación aún) | Todos los de `docs/` | Ninguno en producción | No aplica todavía | Desarrollado en SaaS |
