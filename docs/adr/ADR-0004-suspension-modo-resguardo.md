# ADR-0004 · Suspensión por impago: modo resguardo

- Estado: **Aprobada** por el propietario el 2026-12-12 (Informe de Auditoría Inicial, decisión S4).
- Alternativas descartadas: ver sección S del informe.

## Contexto
Bloquear checadas por impago dejaría al cliente sin registro legal y con huecos en su historia.

## Decisión
Tras 15 días de gracia, la cuenta entra en modo resguardo: se siguen aceptando checadas, se bloquean reportes, incidencias, configuración y administración, salvo pago, cuenta y exportación histórica. El pago confirmado reactiva automáticamente.

## Consecuencias
Sustituye la regla de §156 'no nuevas checadas'. Coste de infraestructura de clientes morosos acotado por la política de cancelación.
