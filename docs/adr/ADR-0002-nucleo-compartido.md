# ADR-0002 · Núcleo compartido con POLARUS

- Estado: **Aprobada** por el propietario el 2026-12-12 (Informe de Auditoría Inicial, decisión S2).
- Alternativas descartadas: ver sección S del informe.

## Contexto
POLARUS y el SaaS deben compartir reglas del Checador pero ser operativa y legalmente independientes; la titularidad del núcleo está pendiente (§122).

## Decisión
Repositorios separados. Se comparte un contrato versionado (`docs/CHECADOR_CORE_CONTRACT.md`) y vectores de prueba en JSON (`core-contract/vectors/`). Cada lado implementa el contrato y debe pasar los mismos vectores. La transferencia se hace con prompts autocontenidos (`docs/POLARUS_SYNC.md`).

## Consecuencias
Duplicación controlada de la lógica de reglas. Ningún artefacto de código cruza entre proyectos. Todo cambio registra su origen para resolver §122.
