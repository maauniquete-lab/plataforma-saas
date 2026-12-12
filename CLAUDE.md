# Reglas del proyecto para Claude Code

Responde y documenta en español.

## Estado
- Fase actual: **F0 Fundaciones**. No escribir código de producción hasta que el propietario autorice la Fase 1.
- Fuente de verdad de las decisiones: `docs/adr/`. No contradecir una ADR vigente sin una ADR nueva aprobada.

## Principios inviolables (resumen; texto completo en `docs/PLATFORM_MASTER.md`)
1. Una checada original no se edita ni se borra. Correcciones = registros nuevos vinculados.
2. No se inventan eventos, horas ni coordenadas.
3. El PIN nunca da acceso administrativo. Nunca se guarda ni se registra en logs.
4. El tenant sale de la sesión del servidor, nunca del navegador. RLS en PostgreSQL + filtro en aplicación.
5. Una función secundaria nunca detiene la función de checar.
6. Cumplimiento básico no se bloquea por plan. Bajar de plan o cancelar no destruye ni secuestra datos.
7. Sin biometría, sin rastreo continuo, sin IA dentro del producto.
8. Nunca decir "certificado oficialmente" ni "100 % legal".
9. POLARUS es independiente: no se comparten código, datos, sesiones ni infraestructura (ADR-0002).

## Agentes
Equipo y nombres en `docs/AGENTS.md` y `.claude/agents/`. Los nombres deben ser distintos de los de POLARUS.
Ningún agente publica cambios sensibles (precio, cumplimiento, seguridad, producción, contratos, afirmaciones legales).

## Interfaz
Usar los skills de `.claude/skills/` (Emil Kowalski): `mobile-native` para la PWA, `animate` y
`remove-animations` para movimiento, `interrupt-ui` y `break-ui` antes de cerrar una interfaz.

## Registro de cambios
Todo cambio deja entrada en `docs/CHANGELOG.md` con el formato del Registro Maestro de Cambios.
