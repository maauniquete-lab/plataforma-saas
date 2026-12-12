# Plan de recuperación ante desastres

- Dueño: Cecilia
- Fase en que se completa: F1
- Estado: **borrador ejecutable** (F1). Los pasos marcados con ⏸ esperan autorización de Mauricio.

Reconstrucción completa en otro workspace o proveedor (§104).

## Objetivos internos

Disponibilidad 99.5 %; RPO 24 h (1 h al salir de beta); RTO 4 h (2 h al salir de beta). No contractuales (§115).

## Piezas

| Pieza | Dónde | Archivo |
|---|---|---|
| Servicio web | Railway, proyecto propio, región us-east4 (ADR-0005) | `Dockerfile`, `railway.json`, `scripts/iniciar.sh` |
| Migraciones | preDeploy del servicio web, con el rol dueño | `scripts/migrar.sh`, `scripts/sql/permisos_app.sql` |
| Base de datos | Postgres de Railway, rol `app` sin SUPERUSER ni BYPASSRLS | `docs/MULTITENANCY.md` |
| Respaldo diario | Servicio cron de Railway → bucket de otro proveedor, cifrado con age | `Dockerfile.respaldo`, `scripts/respaldar.sh` |
| Restauración de prueba | Semanal, en una base desechable | `scripts/restaurar_y_verificar.sh`, `manage.py verificar_cadenas` |

## Respaldos

1. Nativos de Railway (los del plan Pro).
2. `pg_dump` diario 09:00 UTC (03:00 en Ciudad de México), cifrado con la llave pública age `RESPALDO_AGE_RECIPIENT`, con su SHA-256, en un bucket S3 compatible **de otro proveedor**. Retención: 30 diarios + 12 mensuales (regla de ciclo de vida del bucket).
3. La llave privada age vive fuera de Railway y fuera del repositorio: gestor de contraseñas de Mauricio + copia impresa en sobre.
4. Restauración automática semanal: descarga el último respaldo, lo restaura en una base desechable y corre `verificar_cadenas`. Si falla, alerta.

## Reconstrucción paso a paso

1. ⏸ Crear el proyecto en Railway (o en el proveedor alterno) con un servicio Postgres 17.
2. ⏸ Crear el servicio web desde este repositorio; Railway detecta `railway.json` y construye el `Dockerfile`.
3. Rol de la aplicación: lo crea (o ajusta) el preDeploy si existe `APP_DB_PASSWORD`, siempre sin SUPERUSER ni BYPASSRLS (`scripts/sql/rol_app.sql`). Cambiar esa variable y redesplegar rota la clave.
4. Variables del servicio web (ver `.env.example`): `DJANGO_SECRET_KEY`, `PIN_HMAC_SECRET`, `TOTP_ENCRYPTION_KEY`, `SYNC_RSA_PRIVATE_KEY_PEM`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DATABASE_URL` (rol `app`), `MIGRATION_DATABASE_URL` (superusuario), `APP_DB_ROLE=app`, `APP_DB_PASSWORD`.
   - En una reconstrucción, `DJANGO_SECRET_KEY`, `PIN_HMAC_SECRET`, `TOTP_ENCRYPTION_KEY` y `SYNC_RSA_PRIVATE_KEY_PEM` **deben ser los mismos** que antes: sin ellos los PIN existentes dejan de validar, los administradores pierden su segundo factor y las checadas sin conexión pendientes no se pueden descifrar. Se guardan junto a la llave age.
5. Restaurar el último respaldo: `scripts/restaurar_y_verificar.sh <respaldo> <llave-age> <MIGRATION_DATABASE_URL>`. El script se niega si la URL contiene «prod»; en una reconstrucción real se usa una URL sin esa palabra y se deja constancia en el registro de incidentes.
6. Desplegar. El preDeploy migra y vuelve a otorgar permisos. Revisar `/salud/`.
7. Correr `python manage.py verificar_cadenas`: todas las empresas deben salir íntegras.
8. Apuntar el dominio y avisar a los clientes según `SECURITY.md` (respuesta a incidentes).

## Simulacros

- Trimestral: reconstrucción completa en un workspace de prueba, cronometrada contra el RTO. Se registra fecha, duración y hallazgos aquí.
- El job `imagen` de CI ya prueba en cada PR los pasos 2, 3, 4 y 6 contra un Postgres vacío.

| Fecha | Tipo | Duración | Resultado |
|---|---|---|---|
| _Pendiente_ | | | |
