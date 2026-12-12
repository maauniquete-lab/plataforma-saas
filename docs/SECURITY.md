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

## Panel administrativo (implementado en Fase 1)

- Entrada con correo y contraseña. Las contraseñas se guardan con **Argon2id** (`Argon2PasswordHasher` de Django 5.2: 100 MiB de memoria, 2 pasadas, paralelismo 8), por encima del mínimo de OWASP (19 MiB, 2 pasadas, paralelismo 1). Mínimo 12 caracteres y rechazo de contraseñas comunes o solo numéricas. Una prueba falla si el algoritmo deja de ser Argon2id o baja de esos parámetros. Tras 5 fallos por correo e IP en 15 minutos, se pide esperar. **Pendiente:** caché compartido (Redis) cuando haya más de una instancia.
- Verificación en dos pasos (TOTP, RFC 6238), obligatoria para el PROPIETARIO y opcional para RH y Supervisor. La contraseña sola no abre sesión: queda un estado pendiente de 5 minutos. El secreto se cifra con `TOTP_ENCRYPTION_KEY`; un código aceptado no se reusa; 5 fallos por usuario en 15 minutos piden esperar. Hay 10 códigos de recuperación de un solo uso (solo se guarda su HMAC). Desactivarlo es tarea de soporte con verificación de identidad por fuera.
- Roles: PROPIETARIO y RH leen y escriben; SUPERVISOR solo lee tablero, trabajadores y reportes. Solo el PROPIETARIO exporta todo.
- La empresa se elige en el servidor entre las membresías activas; el middleware la revalida en cada petición.
- El PIN temporal y el enlace de activación se muestran una sola vez, con `Cache-Control: no-store`, y nunca se guardan en la auditoría.
- El enlace de activación usa el fragmento (`/checar/#activar=…`) para que el código no llegue a bitácoras del servidor ni al encabezado Referer.
- Toda acción administrativa queda en `EventoAuditoria` (RLS forzada, solo inserción): quién, qué, cuándo, antes, después, motivo e IP. Restablecer un PIN y revocar un dispositivo exigen motivo.
- Los CSV neutralizan celdas que empiezan con `= + - @` para evitar inyección de fórmulas.
- La exportación completa no incluye hashes ni huellas de PIN ni credenciales de dispositivos, e incluye un `manifest.json` con SHA-256 por archivo y el resultado de verificar la cadena de checadas.
