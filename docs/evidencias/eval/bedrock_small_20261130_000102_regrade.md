# Resultados de evaluación (RECALIFICADO) — bedrock / tier=small

Fecha: 2026-11-30 00:01:02 · Tareas: 36 · Modelos: us.amazon.nova-2-lite-v1:0

| KPI | Valor |
|---|---|
| Task Success Rate | 94.4 % |
| Tool-Call Success Rate | 100.0 % |
| Error Handling Rate | 100.0 % |
| Respuestas con cifras verificadas | 97.2 % |
| Escalamiento small→large | 0.0 % |
| Errores del proveedor LLM (controlados) | 0 |
| Latencia de resolución p50 / p95 | 3889.2 / 6526.4 ms |
| Pasos promedio por tarea | 2.17 |
| Tool calls promedio por tarea | 1.03 |
| Tokens promedio entrada / salida | 6438 / 153 |

## Éxito por categoría

| Categoría | Éxito |
|---|---|
| inventario | 9/9 |
| respaldos | 6/7 |
| costos | 8/9 |
| acciones | 2/2 |
| workflow | 4/4 |
| errores | 5/5 |

## Tareas fallidas

- **respaldos-07** (verified): ¿Qué recursos no tienen ninguna política de respaldo asignada?
- **costos-04** (numbers): ¿Cuánto varió el costo de File Storage en los últimos 10 días frente a los 10 días anteriores?

## Cambios respecto a la calificación original

- costos-05: FAIL → OK
- workflow-04: FAIL → OK
