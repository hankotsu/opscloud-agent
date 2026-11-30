# Hallazgos de la evaluación v1 y correcciones

Corridas del 30/11/2026 con 36 tareas, en us-east-2, con tools en AWS Lambda.

## Resultados v1 (calificación original)

| Configuración | Task Success | Cifras verificadas | p50 / p95 | Tokens entrada / salida | Escalamiento |
|---|---|---|---|---|---|
| Nova 2 Lite (small) | 88,9 % | 97,2 % | 3,9 / 6,5 s | 6.438 / 153 | — |
| Claude Sonnet 4.6 (large) | 83,3 % | 88,9 % | 5,3 / 10,0 s | 6.951 / 363 | — |
| Router small-first | 91,7 % | 97,2 % | 3,7 / 6,6 s | 6.729 / 168 | 2,8 % |

## Análisis de las tareas fallidas

| Tarea | Modelo | Clasificación | Evidencia | Corrección |
|---|---|---|---|---|
| respaldos-01, 02, 07, costos-05 | large | **Falso positivo del verificador** | Los números de fila de tablas markdown (`\| 1 \|`, `\| 2 \|`…) se marcaron como cifras no verificadas | El verificador ignora la columna de numeración de tablas (`orchestrator/app/verifier.py`) |
| respaldos-07 | small | **Diseño de la tool** | El modelo contó la lista ("2 recursos"); ese conteo no estaba en la salida de la tool | `get_backup_status` devuelve `count_by_reason` |
| inventario-08 | large | **Diseño de la tool (descripción)** | El modelo afirmó que la tool no entrega OCPUs ni memoria; sí los entrega, pero la descripción no lo decía | La descripción lista los campos devueltos |
| inventario-05 | large | **Diseño de la tool (descripción)** | 8 llamadas, una por tipo, en vez de 1; no dio el total | La descripción indica que omitir `resource_type` busca en todos los tipos |
| costos-05 | small | **Calificador estricto** | Respuesta correcta ("Portal Clientes", "Facturación") contra lo esperado `portal-clientes` / `facturacion` | Normalización de tildes, mayúsculas y guiones |
| workflow-04 | small | **Calificador estricto** | Respuesta correcta ("está cumpliendo") contra la palabra clave "cumple" | Raíz `cumpl` en las palabras clave |
| costos-04 | small | **Error real del modelo** | Interpretó "últimos 10 días" como 20–29/10 en lugar de 21–30/11. Las cifras son reales pero del periodo equivocado: el verificador no puede detectarlo (ADR-004) | Sin corrección. Se documenta como limitación; el modelo large respondió bien |

## Hallazgos para el documento

1. **El modelo grande no fue el mejor.** Sonnet 4.6 produce respuestas más elaboradas (tablas, totales) y eso lo expone más al verificador. Sus fallas reales vinieron de **descripciones de tools incompletas**: es más conservador y no supone campos que la descripción no menciona.
2. **El router small-first fue la mejor configuración** en éxito, latencia y tokens de salida, escalando solo 1 de 36 tareas.
3. **La calidad del contrato de la tool (descripción y salida) pesa tanto como el modelo:** 3 de las 7 fallas se corrigen en la tool, no en el prompt.
4. **Límite del verificador numérico:** detecta cifras inventadas, pero no cifras reales del periodo o recurso equivocado (costos-04), ni afirmaciones no numéricas (evidencias 07/07b).

## Método de recalificación

`eval/regrade.py` recalifica **las mismas respuestas guardadas**, sin volver a llamar a los modelos:
1. re-ejecuta en local las mismas llamadas a tools (son determinísticas);
2. re-verifica con el verificador corregido, **quitando de las salidas los campos agregados después de la
   corrida** (`count_by_reason`), para que solo cuente la información que el modelo realmente vio;
3. califica con las expectativas actualizadas.

Así se separa el efecto de corregir **la regla de medición** (v1 recalificado) del efecto de mejorar **el sistema** (v2: descripciones y `count_by_reason`, que requieren nuevas corridas).
