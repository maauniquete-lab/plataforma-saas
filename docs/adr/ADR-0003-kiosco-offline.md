# ADR-0003 · PIN en kiosco sin conexión

- Estado: **Aprobada** por el propietario el 2026-12-12 (Informe de Auditoría Inicial, decisión S3).
- Alternativas descartadas: ver sección S del informe.

## Contexto
Validar un PIN de 4 dígitos offline obligaría a guardar en la tableta algo que se rompe por fuerza bruta en segundos.

## Decisión
Offline, el kiosco acepta la checada sin validar el PIN y muestra 'Registrada, pendiente de confirmar' con folio provisional. El servidor valida el PIN al sincronizar. Si no corresponde, la checada queda rechazada y auditada (nunca se borra el intento). La tableta no guarda hashes de PIN.

## Consecuencias
El trabajador puede no ver su nombre en la confirmación offline. Se necesita un flujo de aviso al administrador para checadas rechazadas al sincronizar.
