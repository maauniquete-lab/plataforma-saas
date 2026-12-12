# Multiempresa

- Dueño: Rebeca
- Fase en que se completa: F1
- Estado: esqueleto (F0)

Esquema compartido + tenant_id + Row-Level Security de PostgreSQL + filtro en la aplicación (§98).

## Reglas

1. El tenant se fija en el servidor desde la sesión y se aplica con `SET LOCAL app.tenant_id` por transacción.
2. Todas las tablas de cliente tienen política RLS; la app usa un rol sin BYPASSRLS.
3. Manager de Django que filtra por empresa (segunda capa).
4. Ids públicos UUID.
5. Panel maestro con rol y sesión distintos; acceso identificable solo con motivo, permiso y auditoría.

## Pruebas de acceso cruzado

Suite generada que recorre todas las rutas y modelos con ids de otra empresa y exige 404. Bloquea el merge.

## Alertas

_Pendiente: se completa en la fase indicada._
