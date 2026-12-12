-- Crea o ajusta el rol de la aplicación con la clave de APP_DB_PASSWORD. Idempotente.
-- Siempre deja el rol sin SUPERUSER, BYPASSRLS, CREATEDB ni CREATEROLE: así RLS aplica a la aplicación.
\set QUIET on
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE', :'rol', :'clave')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'rol') \gexec
SELECT format('ALTER ROLE %I LOGIN PASSWORD %L NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE', :'rol', :'clave') \gexec
