# Documento final — esqueleto alineado a la rúbrica del P3 (100 pts)

> Objetivo: 20–25 páginas. Cada sección indica **qué evalúa la rúbrica**, de dónde sale el contenido del repo y
> qué evidencia agregar. Las secciones transversales (secretos, alta disponibilidad, pruebas) cubren los 12 pasos
> del README general del curso.

| # | Sección | Pts | Fuente en el repo | Evidencia a agregar |
|---|---|---|---|---|
| 1 | Caso de uso y KPIs | 10 | `docs/00`, `docs/03` | Usuarios, flujo, límites, I/O JSON, tabla de KPIs con metas |
| 2 | Modelo e infraestructura | 10 | ADR-001, ADR-004, `config.py` | Tabla comparativa de modelos (tool calling, latencia, costo, riesgos) con resultados medidos |
| 3 | Patrón agentic (ReAct + tool calling) | 10 | `docs/01` §2, ADR-004 | Diagrama ReAct, mecanismo de decisión, manejo de contexto, trade-offs |
| 4 | Contenerización | 8 | `Dockerfile`, `docs/04` | Salida de Trivy, tamaño de la imagen, multi-stage y sin root |
| 5 | Tooling serverless | 8 | `tools/`, `infra/terraform/lambdas.tf` | Captura de la consola Lambda, contrato JSON, idempotencia (ADR-003) |
| 6 | Arquitectura de la solución | 10 | `docs/01` §1 | Diagrama Mermaid exportado y tabla de componentes |
| 7 | Diseño del conjunto de tools | 10 | `docs/02_catalogo_tools.md` | Schemas, códigos de error, documentación para el LLM |
| 8 | Workflows serverless | 6 | `docs/01` §3, ASL, ADR-002 | Captura de una ejecución, reintentos y Catch |
| 9 | CI/CD | 6 | `.github/workflows/*`, ADR-006 | Captura de runs en verde, OIDC, fases del deploy |
| 10 | Costos y performance | 7 | `docs/05`, `scripts/cost_model.py` | Tabla small/large/router, costo por 1k tokens y por invocación |
| 11 | Observabilidad, logs y auditoría | 7 | `docs/06` §5 | Trace map de X-Ray, consulta de Logs Insights, trazabilidad prompt → acción → respuesta |
| 12 | Documentación final | 8 | Este documento | Guía de usuario, guía de administrador, riesgos |

---

## 1. Definición del caso de uso

- **Problema:** el equipo de operaciones pierde tiempo cruzando inventario, respaldos y costos en consolas distintas,
  y las respuestas con cifras incorrectas generan decisiones erradas.
- **Usuarios objetivo:** ingeniero de guardia (ops-oncall), analista FinOps, líder de infraestructura.
- **Flujo de tareas:** consulta → el agente decide la tool → resultado → respuesta verificada, o acción (ticket,
  notificación, investigación).
- **Límites:**
  - No ejecuta cambios sobre infraestructura; solo lee y registra acciones.
  - Datos 100 % sintéticos.
  - Sin memoria entre conversaciones.
  - Cobertura de costos del 01/09 al 30/11/2026.
- **Inputs/outputs:** `POST /v1/agent/run {question, tier?}` → `{answer, verified, tool_calls[], steps, usage,
  latency_ms, trace_id}`.
- **KPIs:** tabla de `docs/03`.

## 2. Selección del modelo

- **Criterios:** razonamiento, tool calling nativo, latencia, costo y riesgo de alucinación.
- **Candidatos evaluados:**
  - Bedrock small: Nova 2 Lite (o Claude Haiku).
  - Bedrock large: Claude Sonnet 4.6.
  - Ollama: qwen2.5 3b y 7b como línea base self-hosted.
- *Tabla con resultados medidos (completar).*
- **Riesgos y restricciones:** acceso a modelos, cuotas de tokens por minuto, cambios de versión de modelos y
  costo del tier large.

## 3. Patrón de diseño

- **Patrón principal:** ReAct + tool calling (diagrama en `docs/01` §2).
- **Patrones complementarios:**
  - Guardrail: verificador de cifras.
  - Self-reflection: autocorrección.
  - Small-to-big cascade: router y escalamiento.
- **Trade-offs:** más pasos implican más tokens; la autocorrección sube la latencia; el verificador no detecta una
  cifra real atribuida al concepto equivocado.

## 4. Contenerización
*Multi-stage, slim, uid 10001, HEALTHCHECK, Lambda Web Adapter (una imagen para local y Lambda), Trivy y ECR scan.*

## 5. Tooling serverless
*Seis Lambdas, contrato envelope, validación de entrada, idempotencia, logs estructurados, mínimo privilegio.*

## 6. Arquitectura
*Diagrama de `docs/01` §1 y justificación por componente.*

## 7. Conjunto de tools
*Resumen de `docs/02` y un ejemplo completo de entrada y salida, OK y error, por tool.*

## 8. Workflow
*State machine, reintentos con backoff y jitter, Catch, idempotencia, integración desde el agente.*

## 9. CI/CD
*Dos pipelines (ci y deploy), OIDC sin claves, despliegue en dos fases, smoke test.*

## 10. Costos y performance
*Método, tablas medidas, palancas y ahorro del router frente a solo large.*

## 11. Observabilidad
*Logs JSON (`tool_call`, `agent_tool_call`, `agent_run`), X-Ray activo, trazabilidad por `trace_id`.*

## 12. Riesgos y mitigaciones
*Tabla de riesgos técnicos (cuotas, acceso a modelos, cold start, alucinación) y OWASP LLM de `docs/04`.*

---

## Anexo A — Guía de usuario

1. Qué puede preguntar: ejemplos por categoría tomados de `eval/tasks.jsonl`.
2. Cómo pedir acciones: "crea un ticket…", "avisa a finops…", "investiga el respaldo de…".
3. Cómo leer la respuesta: `verified`, tools usadas y advertencias.
4. Limitaciones y qué hacer cuando el agente no puede responder.

## Anexo B — Guía de administrador
Basada en `docs/06_runbook_despliegue.md`: prerrequisitos, bootstrap, despliegue, variables, monitoreo, alta
disponibilidad y DR, limpieza.
