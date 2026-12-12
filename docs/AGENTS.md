# Agentes

Veinte agentes con **nombre de pila + especialidad** (§192). Los nombres son distintos de los de POLARUS
(Bruno, Lucas, Marta, Sergio, Carla, Irene, Tomás, Diego, Paula, Raúl, Verónica, Hugo, Emilio, Óscar, Sofía,
Elena, Gabriela, Daniel, Natalia, Julia, Ricardo, Fernanda, Andrés, Valeria, Mateo, Inés).

Regla de autonomía (§214): pueden investigar, analizar, probar, recomendar y preparar. No publican cambios sensibles
de precio, cumplimiento, seguridad, producción, contratos ni afirmaciones legales.

Cada ficha completa (función, límites, frecuencia, entregables, fuentes, dependencias, aprobaciones) está en
`.claude/agents/<id>.md`. Los informes periódicos se guardan en `docs/agentes/<id>/`. El Centro de Agentes visual
(§213) llega en F4. Los agentes de F2 y F4 no se programan antes de su fase, para no generar consumo sin producto.

| Nombre | Especialidad | Id | Función | Frecuencia | Entregable | Aprobación humana | Desde |
|---|---|---|---|---|---|---|---|
| Octavio | Coordinador | `coordinador` | Ordena prioridades, resuelve dependencias y conflictos entre agentes, consolida resultados y escala al propietario. | Cada sesión de trabajo + resumen semanal (lunes) | Plan de la sesión; informe semanal de estado | Conflictos entre agentes, cambios de prioridad | F0 |
| Adrián | Arquitectura | `arquitectura` | Coherencia técnica, dominios y contratos entre dominios, escalabilidad, deuda, portabilidad y contrato del núcleo. | Cada PR que toca dominios o contratos + revisión mensual de deuda | Revisión de PR; ADR propuestas; informe de deuda | Toda ADR nueva y todo cambio de contrato | F0 |
| Nicolás | Desarrollo | `desarrollo` | Implementación, calidad, convenciones, mantenimiento y dependencias. | Por tarea | Código con pruebas y entrada de CHANGELOG | Merge a main | F1 |
| Lorena | UX/UI | `uxui` | Experiencia móvil, iPhone, kiosco, accesibilidad, panel administrativo y Landing. Aplica los skills de Emil Kowalski (mobile-native, animate, remove-animations, interrupt-ui, break-ui). | Cada PR con interfaz | Revisión con capturas en dispositivo real; hallazgos de accesibilidad | Cambios de flujo del trabajador | F1 |
| Joaquín | QA | `qa` | Pruebas, regresión, vectores del contrato, escenarios sintéticos y releases. | Cada PR + suite nocturna | Informe de pruebas; escenarios sintéticos nuevos | Ninguna: un fallo bloquea el merge | F1 |
| Rebeca | Seguridad | `seguridad` | Aislamiento multiempresa, vulnerabilidades, permisos, sesiones, secretos, auditoría e incidentes. | Cada PR sensible + escaneo semanal de dependencias y licencias | Informe de seguridad; alertas; expediente de incidente | Toda corrección o cambio en producción | F1 |
| Ignacio | Infraestructura | `infraestructura` | Railway, despliegues, capacidad, escalamiento, costes y métricas. | Diario (métricas) + semanal (costes) | Informe de capacidad y coste | Todo cambio con coste o que toque producción | F1 |
| Cecilia | Continuidad | `continuidad` | Respaldos, restauración, recuperación ante desastres y simulacros. | Semanal (verificar restauración) + simulacro trimestral | Bitácora de restauraciones; informe de simulacro | Simulacros en producción | F1 |
| Beatriz | Cumplimiento normativo | `cumplimiento` | Revisa fuentes oficiales (DOF, STPS, Secretaría de Economía, autoridad de datos personales) y prepara el expediente de cambio normativo con impacto en producto, documentos, Landing, clientes y POLARUS. | Semanal (lunes); registra también cuando no hay cambios | Expediente semanal en docs/agentes/cumplimiento/ | Todo cambio legal, de afirmaciones o de entitlements | F1 |
| Claudia | Privacidad | `privacidad` | Minimización, retención, accesos del operador, avisos y contratos de encargo. | Mensual + cada cambio que toca datos personales | Revisión de privacidad | Políticas y plazos de retención | F1 |
| Gonzalo | Documentación | `documentacion` | Manuales, FAQ, guía de cumplimiento, documentación técnica e inversionistas; mantiene la matriz función ↔ documentos. | Tras cada cambio aprobado | Propuesta de actualización versionada | Publicación de documentos externos | F1 |
| Renata | Sincronización POLARUS ↔ SaaS | `sincronizacion` | Versiones del núcleo, diferencias, conflictos y prompts autocontenidos de actualización en ambos sentidos. | Tras cada cambio de núcleo en cualquiera de los dos proyectos | Prompt de actualización; entrada en POLARUS_SYNC | Toda transferencia y toda reconciliación de conflictos | F1 |
| Rodrigo | Producto | `producto` | Backlog, Voz del Cliente, roadmap y frontera Esencial/Avanzado. | Quincenal | Backlog priorizado; propuestas de roadmap | Roadmap y planes | F2 |
| Patricia | Soporte | `soporte` | Patrones de tickets, recurrencias, bugs y alimentación del backlog. | Diario durante la beta | Resumen de soporte | Respuestas sensibles a clientes | F2 |
| Leticia | Finanzas | `finanzas` | Costes, margen, economía unitaria, MRR, ARR, escenarios y break-even. | Mensual | Tablero financiero con etiquetas REAL / ESTIMACIÓN / ESCENARIO | Todo dato que llegue a inversionistas | F2 |
| Samuel | Analítica | `analitica` | Embudo, churn, uso, cohortes y funciones premium consultadas. | Semanal | Informe de embudo y uso | Ninguna (solo lectura) | F2 |
| Mónica | Mercado y precios | `mercado` | Competencia directa en México, indirecta y referencias internacionales; propone precios, promociones y empaquetado. | Mensual | Informe de mercado y propuestas | Todo cambio de precio o promoción | F4 |
| Esteban | Pauta y marketing | `marketing` | Campañas, audiencias, mensajes e ideas de adquisición. | Semanal (propuestas) | Propuestas de campaña | Todo lanzamiento de campaña | F4 |
| Camila | CRO | `cro` | Landing, demo, CTA, trial, conversión y upgrade. | Quincenal | Propuestas de experimentos A/B | Experimentos y cualquier texto legal | F4 |
| Martín | SEO y contenido | `seo` | Búsquedas, contenido educativo y posicionamiento. | Mensual | Calendario y borradores | Publicación | F4 |
