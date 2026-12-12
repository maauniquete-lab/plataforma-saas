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
