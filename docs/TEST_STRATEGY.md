# Estrategia de pruebas

- Dueño: Joaquín
- Fase en que se completa: F1
- Estado: esqueleto (F0)

Una actualización no termina hasta que pasa la suite del núcleo (§113).

## Capas

1. Vectores del contrato (pytest) · cada PR · bloquea
2. Propiedades (Hypothesis) · cada PR · bloquea
3. Acceso cruzado generado · cada PR · bloquea
4. Integración con PostgreSQL real · cada PR · bloquea
5. Offline punta a punta (Playwright, Chromium y WebKit)
6. Escenarios sintéticos (§111)
7. Pagos con pasarela simulada y sandbox
8. Carga (k6)
9. Dispositivo real y accesibilidad (axe, break-ui, interrupt-ui)

## Escenarios sintéticos

_Pendiente: se completa en la fase indicada._
