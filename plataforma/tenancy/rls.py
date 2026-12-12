"""Operaciones de migración para activar Row-Level Security en una tabla de cliente."""
from django.db import migrations

POLITICA = "aislamiento_empresa"


def activar_rls(tabla: str) -> migrations.RunSQL:
    condicion = "empresa_id = NULLIF(current_setting('app.empresa_id', true), '')::uuid"
    return migrations.RunSQL(
        sql=[
            f'ALTER TABLE "{tabla}" ENABLE ROW LEVEL SECURITY',
            # FORCE aplica la política también al dueño de la tabla (el rol de la aplicación).
            f'ALTER TABLE "{tabla}" FORCE ROW LEVEL SECURITY',
            f'CREATE POLICY {POLITICA} ON "{tabla}" USING ({condicion}) WITH CHECK ({condicion})',
        ],
        reverse_sql=[
            f'DROP POLICY IF EXISTS {POLITICA} ON "{tabla}"',
            f'ALTER TABLE "{tabla}" NO FORCE ROW LEVEL SECURITY',
            f'ALTER TABLE "{tabla}" DISABLE ROW LEVEL SECURITY',
        ],
    )


def solo_insercion(tabla: str) -> migrations.RunSQL:
    """Rechaza UPDATE y DELETE desde cualquier rol, incluida la aplicación (§27)."""
    funcion = "rechazar_modificacion"
    return migrations.RunSQL(
        sql=[
            f"""CREATE OR REPLACE FUNCTION {funcion}() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'registro de solo insercion: % no permitido en %', TG_OP, TG_TABLE_NAME
                    USING ERRCODE = 'insufficient_privilege';
            END $$""",
            f'CREATE TRIGGER solo_insercion BEFORE UPDATE OR DELETE ON "{tabla}" FOR EACH ROW EXECUTE FUNCTION {funcion}()',
            f'CREATE TRIGGER solo_insercion_truncate BEFORE TRUNCATE ON "{tabla}" FOR EACH STATEMENT EXECUTE FUNCTION {funcion}()',
        ],
        reverse_sql=[
            f'DROP TRIGGER IF EXISTS solo_insercion ON "{tabla}"',
            f'DROP TRIGGER IF EXISTS solo_insercion_truncate ON "{tabla}"',
        ],
    )
