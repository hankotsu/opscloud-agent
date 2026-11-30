# KPIs y evaluación

## Set de evaluación

`eval/tasks.jsonl` contiene 36 tareas generadas por `eval/generate_tasks.py`. La verdad de referencia es la salida
determinística de la tool correcta: el eval mide al **agente** (si elige la tool correcta, arma bien los argumentos y
no inventa cifras); cada tool tiene además sus propias pruebas unitarias.

| Categoría | Tareas | Qué prueba |
|---|---|---|
| inventario | 9 | Filtros, conteos exactos, etiquetas faltantes, volúmenes sin asociar, región DR |
| respaldos | 7 | Cumplimiento de RPO, horas desde el último éxito, recursos sin política |
| costos | 9 | Totales por periodo, top-N, filtros, comparación contra el periodo anterior |
| acciones | 2 | Crear ticket, notificar (idempotentes) |
| workflow | 4 | Investigación de respaldo vía Step Functions: severidad, ticket y notificación |
| errores | 5 | Fechas sin cobertura, ID inexistente, operación no aplicable: no debe inventar |

Criterio de éxito por tarea (todas las condiciones aplicables):
- respuesta final dentro del límite de pasos;
- cifras verificadas;
- se llamó a las tools requeridas;
- aparecen las cifras esperadas, con tolerancia de redondeo;
- aparecen los textos esperados (IDs, servicios);
- en las tareas de errores, se recibió el código esperado y la respuesta lo explica.

## Definición de KPIs

| KPI | Definición | Meta propuesta |
|---|---|---|
| **Task Success Rate** | tareas exitosas / tareas | ≥ 85 % (large), ≥ 70 % (small) |
| **Tool-Call Success Rate** | llamadas bien formadas / llamadas. Cuentan como mal formadas `VALIDATION_ERROR`, `INTERNAL`, `UPSTREAM_ERROR` y tool inexistente; `NOT_FOUND` u `OUT_OF_RANGE` se consideran llamadas correctas con resultado de negocio | ≥ 95 % |
| **Latencia de resolución** | p50 / p95 del tiempo total de `Agent.run` | p95 < 15 s (Bedrock) |
| **Pasos promedio por tarea** | iteraciones ReAct hasta la respuesta final | ≤ 3 |
| **Errores manejados correctamente** | éxito en la categoría `errores` | 100 % |
| Cifras verificadas | respuestas cuyo verificador aprobó | ≥ 95 % |
| Escalamiento | ejecuciones que pasaron de small a large | reportar (impacta el costo) |
| Costo por tarea / por 1k tokens | `scripts/cost_model.py` sobre tokens medidos | reportar |

## Cómo correr

```bash
# Línea base local (Ollama)
ollama pull qwen2.5:3b && ollama pull qwen2.5:7b
python eval/run_eval.py --provider ollama --tier small
python eval/run_eval.py --provider ollama --tier large

# Bedrock: pequeño vs grande vs router
python eval/run_eval.py --provider bedrock --tier small
python eval/run_eval.py --provider bedrock --tier large
python eval/run_eval.py --provider bedrock            # router small-first + escalamiento

# Costos (completar scripts/pricing.json con precios oficiales)
python scripts/cost_model.py eval/results/<archivo>.json --pricing scripts/pricing.json
```

Cada corrida deja un `.json` (detalle por tarea, con tools, latencias y tokens) y un `.md` (tabla de KPIs y tareas
fallidas) en `eval/results/`.

## Tabla comparativa (completar con resultados reales)

| Configuración | Task Success | Tool-Call Success | p50 / p95 (ms) | Pasos prom. | Costo / tarea (USD) |
|---|---|---|---|---|---|
| Ollama qwen2.5:3b | | | | | 0 (local) |
| Ollama qwen2.5:7b | | | | | 0 (local) |
| Bedrock small | | | | | |
| Bedrock large | | | | | |
| Bedrock router small-first | | | | | |

## Pruebas automatizadas (`pytest`, 72 casos)

| Archivo | Tipo | Cubre |
|---|---|---|
| `test_validator.py` | Unitaria / contrato | El validador propio equivale a `jsonschema` en los casos usados |
| `test_tools.py` | Unitaria / contrato | Cada tool: caso feliz, validación, NOT_FOUND, OUT_OF_RANGE, CONFLICT, idempotencia, envelope y esquema de salida |
| `test_workflow.py` | Integración local | Estructura ASL (referencias, Retry/Catch) y caminos COMPLIANT / P2 / P3 / NOT_FOUND / idempotencia |
| `test_verifier.py` | Unitaria | Extracción de cifras, separadores ambiguos, tolerancia, cifras inventadas |
| `test_agent.py` | Integración (proveedor guionado) | Ciclo ReAct, autocorrección, escalamiento, caché, max_steps, conversión de mensajes Bedrock/Ollama |
| `test_api.py` | Integración HTTP | Endpoints, validación de entrada, API key |
| `test_aws_paths.py` | Integración con Stubber | DynamoDB condicional, falla de SNS, Step Functions síncrono, invocación Lambda, Converse |
| `test_ollama_http.py` | Integración HTTP | Agente completo contra un servidor Ollama falso (formato real de `/api/chat`) |
| `test_eval_grader.py` | Unitaria | Formato de tasks y lógica de calificación |

Cobertura actual: **90 %** de `tools/` y `orchestrator/`.

**Prueba de carga** (pendiente; opcional para la rúbrica): una ráfaga concurrente contra la Function URL con
`scripts/ask_remote.py` dentro de un bucle paralelo, observando concurrencia, throttling y latencia en CloudWatch.
