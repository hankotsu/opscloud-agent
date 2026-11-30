# Resultados de evaluación (RECALIFICADO) — bedrock / tier=router

Fecha: 2026-11-30 00:39:36 · Tareas: 36 · Modelos: us.amazon.nova-2-lite-v1:0, us.anthropic.claude-sonnet-4-6

| KPI | Valor |
|---|---|
| Task Success Rate | 94.4 % |
| Tool-Call Success Rate | 100.0 % |
| Error Handling Rate | 100.0 % |
| Respuestas con cifras verificadas | 100.0 % |
| Escalamiento small→large | 2.8 % |
| Errores del proveedor LLM (controlados) | 0 |
| Latencia de resolución p50 / p95 | 3734.2 / 6604.5 ms |
| Pasos promedio por tarea | 2.11 |
| Tool calls promedio por tarea | 1.08 |
| Tokens promedio entrada / salida | 6729 / 168 |

## Éxito por categoría

| Categoría | Éxito |
|---|---|
| inventario | 9/9 |
| respaldos | 7/7 |
| costos | 7/9 |
| acciones | 2/2 |
| workflow | 4/4 |
| errores | 5/5 |

## Tareas fallidas

- **costos-04** (numbers): ¿Cuánto varió el costo de File Storage en los últimos 10 días frente a los 10 días anteriores?
- **costos-05** (strings): ¿Cuáles son las 3 aplicaciones que más gastaron en noviembre de 2026?

## Cambios respecto a la calificación original

- respaldos-07: FAIL → OK
