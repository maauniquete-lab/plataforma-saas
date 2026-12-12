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

## Punta a punta en navegador (implementado en Fase 1)

`tests/e2e/` abre la PWA compilada en Chrome real (Playwright) contra un servidor Django vivo y la base de pruebas:

- Activar un kiosco con el enlace del panel; el código desaparece de la barra.
- Checar en línea: PIN, «¿Eres …?», entrada con folio definitivo.
- Cortar la red: el kiosco ofrece elegir evento, lo guarda firmado y no envía nada.
- Volver la red: la cola se sincroniza sola, el servidor valida el PIN y guarda la checada como `SIN_CONEXION`.
- PIN incorrecto sin conexión: se conserva y llega como `PIN_NO_VALIDO`.
- Un enlace de activación no sirve en un segundo navegador.

Las tablas de solo inserción rechazan el TRUNCATE con que pytest limpia una prueba transaccional; en la base de
pruebas los disparadores se apagan solo durante esa limpieza y una prueba verifica que quedan encendidos.
Si no hay Chrome o la PWA no está compilada, estas pruebas se omiten con el motivo. Falta la prueba en un iPhone real.
