# ADR-0009 · Pasarela de pagos

- Estado: **Aprobada** por el propietario el 2026-12-12 (Informe de Auditoría Inicial, decisión S9).
- Alternativas descartadas: ver sección S del informe.

## Contexto
Se requieren suscripciones con tarjeta, reintentos y actualización de tarjetas en México.

## Decisión
Stripe para la beta, siempre detrás de la interfaz `AdaptadorPagos`; la lógica comercial nunca llama a Stripe directamente. Reevaluar a los 50 clientes de pago.

## Consecuencias
Comisión mayor que Conekta u Openpay (3.6 % + 3 MXN + 0.7 % Billing a dic 2026). Cambio de proveedor sin tocar la lógica comercial.
