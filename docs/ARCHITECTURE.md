# Arquitectura

- Dueño: Adrián
- Fase en que se completa: F1
- Estado: esqueleto (F0)

Monolito modular con dominios separados por contrato, una base PostgreSQL con RLS y la checada como único camino crítico (ADR-0001).

## Dominios

| Dominio | Dueño de |
|---|---|
| plataforma.identidad | Empresas, usuarios administrativos, sesiones, 2FA, propietario |
| plataforma.organizacion | Centros, áreas, equipos, zona horaria, herencia |
| plataforma.catalogo | Productos, planes, entitlements, feature flags |
| plataforma.comercial | Suscripciones, plazas, prorrateo, promociones |
| plataforma.pagos | Adaptador de pasarela, cobros, reintentos, webhooks |
| plataforma.facturacion | Datos fiscales, adaptador PAC, CFDI |
| plataforma.auditoria | Bitácora de solo inserción |
| plataforma.integridad | Hashes, cadenas, manifiestos, folios, verificación pública, sellador externo |
| plataforma.notificaciones | Bandeja, Web Push, correo, preferencias |
| plataforma.soporte / maestro | Tickets, accesos temporales, dashboard maestro, alertas |
| checador.* | Trabajadores, PIN, instalaciones, horarios, checadas, jornadas, incidencias, documentos, cierres |

Un dominio solo usa otro por su interfaz publicada; import-linter lo vigila (§125).

## Servicios

app-web, app-worker, app-cron, postgres, archivos (bucket), landing. Ver ADR-0005.

## Estrategia offline

Ver `CHECADOR_CORE_CONTRACT.md` regla 10 y ADR-0003.

## Integridad

_Pendiente: se completa en la fase indicada._

## Diagramas

_Pendiente: se completa en la fase indicada._
