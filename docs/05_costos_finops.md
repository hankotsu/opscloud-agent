# Optimización de costos y performance (FinOps)

## Método

Los costos **se calculan con tokens y latencias medidos** en las corridas del eval, no con supuestos.
`scripts/cost_model.py` toma un resultado de `eval/results/` y un archivo de precios oficiales
(`scripts/pricing.json`, copiado de `pricing.example.json`) y entrega:

- Costo LLM por tarea y costo efectivo por 1k tokens.
- Costo serverless por tarea: invocaciones y GB-s de Lambda (orquestador x86 más tools arm64), y Step Functions
  Express (solicitudes más GB-s).
- Costo por 1k tareas y proyección mensual (supuesto: `monthly_tasks`).
- Porcentaje del costo que corresponde al LLM.

> Completar los precios desde las páginas oficiales de AWS (Bedrock, Lambda, Step Functions, DynamoDB, SNS),
> anotando la fecha de consulta. No usar precios de memoria.

## Palancas aplicadas en el diseño

| Palanca | Implementación | Cómo se mide |
|---|---|---|
| Small-first | Router heurístico; tier `small` por defecto | `escalation_rate`, costo router vs. solo large |
| Escalamiento solo si falla | Cascade small → large tras verificación fallida | Δ costo y Δ Task Success entre configuraciones |
| Menos pasos ReAct | Tools que devuelven agregados (`total_matched`, `total_usd`, `delta_pct`); workflow en una sola tool | `avg_steps`, `avg_tool_calls` |
| Caché de llamadas | Llamadas idénticas dentro de una ejecución no se reinvocan | `cached` en las trazas |
| Contexto acotado | `limit` / `top_n` / `truncated`; sin filas crudas | `avg_input_tokens` |
| Serverless arm64 | Tools en Graviton, sin dependencias, 256–512 MB | GB-s por invocación (logs `REPORT`) |
| Workflow EXPRESS | Cobro por ejecución corta frente a STANDARD por transición | Costo por investigación |
| Retención de logs | 14 días | — |
| Guardarraíl de gasto | AWS Budget mensual con alertas | — |

## Tabla a completar

| Configuración | Tokens prom. (in/out) | Costo LLM / tarea | Costo serverless / tarea | Costo / 1k tareas | Ahorro vs. solo large |
|---|---|---|---|---|---|
| Bedrock large | | | | | — |
| Bedrock small | | | | | |
| Router small-first | | | | | |

## Limpieza

```bash
terraform -chdir=infra/terraform destroy       # recursos del proyecto
# El bucket de estado y el rol OIDC (infra/bootstrap) se destruyen al final, tras la evaluación.
```
