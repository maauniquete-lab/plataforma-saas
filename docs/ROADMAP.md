# Roadmap

- Dueño: Rodrigo
- Fase en que se completa: F0
- Estado: esqueleto (F0)

Avance por compuertas, sin fechas comprometidas.

## Fases

| Fase | Compuerta de salida |
|---|---|
| F0 Fundaciones | Autorización expresa del propietario para programar |
| F1 Núcleo obligatorio (MVP) | Criterios de aceptación del MVP |
| F2 Beta comercial mínima | Lista de salida de beta + disposiciones STPS mapeadas |
| F3 Avanzado prioritario | Avanzado usado por clientes reales y margen medido |
| F4 Plataforma comercial completa | Carga demostrada a 3× el pico y soporte estable |
| F5 Expansión | — |

## Roadmap público (§182)

Solo etiquetas: Disponible, Beta, En evaluación, Próximamente.

## Checklist de prelanzamiento (obligatoria)

Decisión del propietario (12 dic 2026): se empieza con el plan actual de Railway; estos puntos se hacen **antes de abrir a clientes**. Ninguno se omite. Cada uno necesita la autorización expresa de Mauricio porque implica costo.

- [ ] **Subir el workspace de Railway a Pro** (ADR-0005). Dueño: Ignacio.
- [ ] **Configurar los respaldos externos**: bucket en Backblaze B2 (recomendado; R2 es la alternativa), llave age generada y guardada fuera de Railway, servicio cron con `Dockerfile.respaldo` y una primera restauración verificada con `scripts/restaurar_y_verificar.sh`. Detalle en `docs/DR_PLAN.md`. Dueña: Cecilia.
