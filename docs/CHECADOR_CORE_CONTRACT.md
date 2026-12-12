# Contrato del núcleo del Checador · CORE-0.2.0

Contrato compartido entre el SaaS y POLARUS (ADR-0002). Cada implementación debe pasar todos los vectores de
`core-contract/vectors/`. Un cambio de regla sube la versión (semver) y añade o cambia vectores; nunca se borra un
vector sin dejar registro en `CHANGELOG.md`.

Estado: **borrador**. Se congela como `CORE-1.0.0` al cerrar la Fase 1.

## Entidades
| Entidad | Campos mínimos | Notas |
|---|---|---|
| Trabajador | id (UUID), identificador interno, nombre, estado | Sin datos de nómina (§9) |
| PIN | hash Argon2id, huella HMAC con llave por empresa | Nunca legible ni recuperable (§7) |
| Instalación | id, tipo (KIOSCO, PERSONAL), llave pública, estado | Sin IMEI (§49) |
| Horario | tipo (FIJO, FLEXIBLE, VARIABLE), zona_horaria IANA, bloques, comida, tolerancias | Herencia: trabajador > horario > puesto > centro > empresa |
| Checada (hecho) | id UUIDv7 generado en cliente, tipo, hora_servidor (UTC), hora_dispositivo, hora_recepcion, instalación, centro esperado y real, ubicación opcional, hash, hash_anterior | **Solo inserción** (§27) |
| Jornada (cálculo) | fecha_jornada, estado, minutos, incidencias | Se recalcula; nunca modifica checadas |
| Incidencia | tipo, evento, minutos, estado, resolución | |
| Declaración / Ajuste / Resolución | referencia a hechos, autor, motivo, fecha | Registros nuevos vinculados (§29) |

## Tipos de evento
`ENTRADA`, `SALIDA_COMIDA`, `REGRESO_COMIDA`, `SALIDA`, `ESPECIAL` (configurable).

## Reglas
1. La secuencia esperada es ENTRADA → SALIDA_COMIDA → REGRESO_COMIDA → SALIDA. Se permite registrar un evento
   aunque falte uno intermedio; el faltante genera incidencia `EVENTO_FALTANTE`, nunca un evento creado por el sistema.
2. La fecha de la jornada es la fecha local de la ENTRADA en la zona del centro. Una jornada que cruza medianoche es una
   sola jornada (§16).
3. Los minutos se calculan con timestamps UTC reales; los cambios de horario (municipios fronterizos) se respetan.
4. `minutos_trabajados_confirmados` solo suma intervalos con ambos extremos registrados.
5. La tolerancia cambia la interpretación, no el registro: un retardo conserva la hora real y crea `RETARDO` con
   minutos contra la hora programada (§21–22).
6. Jornada FLEXIBLE: no existe retardo por hora de inicio (§15).
7. Al evaluar después del fin de la ventana de cierre, la falta de SALIDA crea `OMISION` y la jornada queda `INCOMPLETA`.
8. Idempotencia: un id ya recibido responde `YA_EXISTIA` y no crea otro registro (§28, §53).
9. Integridad: `hash = SHA-256(forma canónica del evento + hash_anterior)` por empresa (§79).
10. Offline: la hora oficial es la del dispositivo si es plausible (no futura más de 2 min respecto a la recepción y
    no más antigua de 7 días); si no lo es, se usa la recepción y se marca `DESFASE_RELOJ` o `SINCRONIZACION_TARDIA`.
    Siempre se conservan hora del dispositivo, hora de recepción y contador local. Nunca se corrige una hora (§55).
    _(Corregido en CORE-0.1.1: la versión 0.1.0 usaba la recepción, lo que habría movido una entrada a la hora de sincronizar.)_

## Estados de jornada
`COMPLETA`, `INCOMPLETA`, `EN_CURSO` (sin salida y aún no evaluada), `NO_PROGRAMADA`, `POSIBLE_AUSENCIA`, `SIN_REGISTRO`.

## Tipos de incidencia
`RETARDO`, `SALIDA_ANTICIPADA`, `OMISION`, `EVENTO_FALTANTE`, `JORNADA_NO_PROGRAMADA`, `POSIBLE_FALTA`,
`FUERA_DE_VENTANA`, `UBICACION_AUSENTE`, `DESFASE_RELOJ`, `PIN_NO_VALIDO_AL_SINCRONIZAR`, `EVENTO_REPETIDO`,
`EVENTO_NO_ESPERADO`.

## Reglas de interpretación añadidas en CORE-0.2.0
- Falta ENTRADA con eventos posteriores, o falta SALIDA al evaluar: `OMISION`. Falta un evento de comida con eventos
  posteriores, o al evaluar con entrada: `EVENTO_FALTANTE`.
- Si hay horario con comida y no se registró ningún evento de comida, el tiempo confirmado es ENTRADA→SALIDA y
  la falta de comida queda como incidencia para revisión.
- `SALIDA_ANTICIPADA`: salida antes de la hora programada, en minutos.
- Un tipo repetido cuenta una sola vez (el primero por hora) y genera `EVENTO_REPETIDO`.
- Pantalla secuencial (§11): cada evento es `COMPLETADO`, `SIGUIENTE`, `EN_ESPERA` u `OMITIDO`.

Referencia: `checador/nucleo/jornada.py` (funciones puras, sin base de datos).

## Vectores actuales
| Id | Caso |
|---|---|
| V001 | Jornada fija completa dentro de tolerancia |
| V002 | Retardo |
| V003 | Nocturno que cruza medianoche |
| V004 | Falta el regreso de comida |
| V005 | Salida olvidada |
| V006 | Jornada flexible |
| V007 | Nocturno en Tijuana con cambio de horario (420 min) |
| V008 | Idempotencia |
