# Seguridad

- Dueño: Rebeca
- Fase en que se completa: F1
- Estado: esqueleto (F0)

Seguridad desde el MVP (§188).

## PIN

Argon2id; huella HMAC con llave por empresa para unicidad; mensaje genérico ante choque; espera progresiva por trabajador, terminal e IP; alerta por patrones; nunca en logs; nunca da acceso administrativo.

## Administradores

Contraseña verificada contra filtraciones; 2FA TOTP obligatoria para propietario principal y panel maestro; sesiones revocables.

## Secretos

Solo en variables de Railway; rotación documentada; tokens de proyecto, no de equipo.

## Respuesta a incidentes (§189)

Detectar → clasificar → contener → preservar → identificar afectados → expediente → causa → corregir → comunicar → postmortem → prevenir.

## Modo emergencia (§108)

_Pendiente: se completa en la fase indicada._

## Modelo de amenazas

_Pendiente: se completa en la fase indicada._

## Instalaciones y modo sin conexión (implementado en Fase 1)

- Credenciales `<empresa>.<instalación>.<secreto>`: solo se guarda el SHA-256 del secreto. La activación es de un solo
  uso y vence en 24 h. Una instalación revocada deja de funcionar al instante.
- Cada dispositivo crea una llave ECDSA P-256 no exportable (Web Crypto) y firma sus eventos sin conexión
  (`id|tipo|hora_dispositivo|contador_local|folio_provisional`). Un evento alterado se rechaza.
- Sin conexión, el PIN se cifra con la llave pública RSA-OAEP de sincronización y queda ligado al id del evento:
  la tableta no puede leerlo y el sobre no sirve para otro evento (ADR-0003).
- Secretos de producción: `DJANGO_SECRET_KEY`, `PIN_HMAC_SECRET`, `SYNC_RSA_PRIVATE_KEY_PEM`.
