# Resultados de evaluación (RECALIFICADO) — bedrock / tier=large

Fecha: 2026-11-30 00:37:00 · Tareas: 36 · Modelos: us.anthropic.claude-sonnet-4-6

| KPI | Valor |
|---|---|
| Task Success Rate | 94.4 % |
| Tool-Call Success Rate | 100.0 % |
| Error Handling Rate | 100.0 % |
| Respuestas con cifras verificadas | 100.0 % |
| Escalamiento small→large | 0.0 % |
| Errores del proveedor LLM (controlados) | 0 |
| Latencia de resolución p50 / p95 | 5343.4 / 9976.2 ms |
| Pasos promedio por tarea | 2.22 |
| Tool calls promedio por tarea | 1.14 |
| Tokens promedio entrada / salida | 6951 / 363 |

## Éxito por categoría

| Categoría | Éxito |
|---|---|
| inventario | 7/9 |
| respaldos | 7/7 |
| costos | 9/9 |
| acciones | 2/2 |
| workflow | 4/4 |
| errores | 5/5 |

## Tareas fallidas

- **inventario-05** (numbers): ¿Qué recursos no tienen la etiqueta owner_team? Dame el conteo y los IDs.
- **inventario-08** (tools, numbers): ¿Cuántas OCPUs y cuánta memoria tiene vm-datalake-prod-03?

## Cambios respecto a la calificación original

- respaldos-01: FAIL → OK
- respaldos-02: FAIL → OK
- respaldos-07: FAIL → OK
- costos-05: FAIL → OK
