import contextvars
import uuid
from contextlib import contextmanager

from django.db import connection, transaction

_empresa_actual: contextvars.ContextVar[uuid.UUID | None] = contextvars.ContextVar("empresa_actual", default=None)


class SinEmpresaActiva(RuntimeError):
    """Se intentó leer datos de una empresa sin empresa activa."""


def empresa_actual() -> uuid.UUID | None:
    return _empresa_actual.get()


def exigir_empresa() -> uuid.UUID:
    empresa_id = _empresa_actual.get()
    if empresa_id is None:
        raise SinEmpresaActiva("No hay empresa activa en este contexto")
    return empresa_id


@contextmanager
def en_empresa(empresa_id: uuid.UUID):
    """Abre una transacción con la empresa fijada para la aplicación y para RLS.

    `set_config(..., true)` dura solo lo que dura la transacción, así que el valor no se filtra a la siguiente
    petición que reutilice la conexión.
    """
    if not isinstance(empresa_id, uuid.UUID):
        empresa_id = uuid.UUID(str(empresa_id))
    token = _empresa_actual.set(empresa_id)
    try:
        with transaction.atomic():
            with connection.cursor() as cur:
                cur.execute("SELECT current_setting('app.empresa_id', true)")
                anterior = cur.fetchone()[0] or ""
                cur.execute("SELECT set_config('app.empresa_id', %s, true)", [str(empresa_id)])
            try:
                yield empresa_id
            finally:
                # Si esta transacción está anidada (savepoint), el valor local seguiría vivo en la exterior:
                # se restaura el anterior para que nunca se filtre la empresa fuera de este bloque.
                if not connection.needs_rollback:
                    with connection.cursor() as cur:
                        cur.execute("SELECT set_config('app.empresa_id', %s, true)", [anterior])
    finally:
        _empresa_actual.reset(token)
