-- Permisos del rol de la aplicación. Idempotente; corre en cada despliegue después de migrar.
-- El rol se crea una sola vez a mano (ver docs/DR_PLAN.md, paso 3):
--   CREATE ROLE app LOGIN PASSWORD '…' NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
GRANT USAGE ON SCHEMA public TO :"rol";
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO :"rol";
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO :"rol";
-- Las tablas de solo inserción las protege un trigger; el GRANT de UPDATE/DELETE no basta para alterarlas.
-- Verificación: el rol nunca debe poder saltarse RLS.
SET app.rol_verificar = :'rol';
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = current_setting('app.rol_verificar', true) AND (rolsuper OR rolbypassrls)) THEN
    RAISE EXCEPTION 'El rol de la aplicación no puede ser SUPERUSER ni BYPASSRLS';
  END IF;
END $$;
