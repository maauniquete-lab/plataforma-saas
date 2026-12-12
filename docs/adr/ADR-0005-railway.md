# ADR-0005 · Railway: workspace Pro, proyecto separado

- Estado: **Aprobada** por el propietario el 2026-12-12 (Informe de Auditoría Inicial, decisión S5).
- Alternativas descartadas: ver sección S del informe.

## Contexto
§100 pide compartir facturación con POLARUS pero independencia operativa. El plan Hobby no permite respaldos nativos.

## Decisión
El workspace actual pasa a plan Pro. El SaaS vive en un proyecto Railway propio con entornos staging y producción, tokens de proyecto, variables y dominio propios, sin red privada ni bases compartidas con POLARUS. Región us-east4.

## Consecuencias
Coste base de 20 USD/mes con 20 USD de consumo incluido. POLARUS también gana respaldos nativos. Migración futura documentada en `infra/` y `docs/DR_PLAN.md`.
