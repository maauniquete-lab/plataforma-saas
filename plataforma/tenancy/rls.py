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
