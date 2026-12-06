# OpsCloud Agent — agente de operaciones cloud con tools serverless y cifras verificadas

Proyecto final **P3 · Arquitectura de Agentes con Serverless y Tools** del curso *Diseño de Infraestructura
Escalable* (BSG Institute).

OpsCloud Agent es un agente **ReAct** que responde y actúa sobre la operación de una nube **100 % sintética**
(Nimbus Andes S.A.C., empresa ficticia):

- consultas de inventario, cumplimiento de respaldos (RPO) y costos;
- creación de tickets y notificaciones idempotentes;
- investigación de respaldos no conformes con un workflow de **AWS Step Functions**.

La regla central es que **ninguna cifra sale del modelo**: un verificador exige que cada número de la respuesta
provenga de una tool. Si no es así, el agente se autocorrige o escala del modelo pequeño al grande.

```
Usuario → Orquestador (FastAPI en Lambda) → Bedrock (Converse + tool use)
                │
                ├─ 6 tools = 6 AWS Lambda (contrato JSON, errores tipados, idempotencia)
                └─ run_backup_investigation → Step Functions EXPRESS → backup → inventario → ticket → notificación
```

Más detalle: [docs/01_arquitectura.md](docs/01_arquitectura.md).

## Entregables

| Entregable | Enlace |
|---|---|
| Video de presentación (30 min) | https://youtu.be/1JshS8JaclI |
| Documento final (docx) | [docs/entregables/OpsCloud_Agent_Documento_Final_P3.docx](docs/entregables/OpsCloud_Agent_Documento_Final_P3.docx) |
| Presentación (pptx) | [docs/entregables/OpsCloud_Agent_Presentacion_P3.pptx](docs/entregables/OpsCloud_Agent_Presentacion_P3.pptx) |
| Guion del video | [docs/entregables/OpsCloud_Agent_Guion_Video_P3.docx](docs/entregables/OpsCloud_Agent_Guion_Video_P3.docx) |
| Evidencias (CI/CD, AWS, eval) | [docs/evidencias/](docs/evidencias/) |
## Inicio rápido (local, sin AWS)

Requisitos: Python 3.12+ y Ollama. En Windows, usar WSL2 para `make`.

```bash
make install && . .venv/bin/activate
make test                                    # 72 pruebas
ollama pull qwen2.5:3b                       # cabe completo en 4 GB de VRAM
make ask Q="¿Qué recursos de PROD no cumplen su política de respaldo?"
make ask Q="Investiga el respaldo de fs-gis-prod-01 y atiéndelo si no cumple."
make eval-local                              # KPIs en eval/results/
```

Con Bedrock y las Lambdas desplegadas:

```bash
OPSCLOUD_PROVIDER=bedrock OPSCLOUD_TOOL_MODE=lambda python -m orchestrator.cli "..."
```

Despliegue completo: [docs/06_runbook_despliegue.md](docs/06_runbook_despliegue.md).

## Estructura

| Ruta | Contenido |
|---|---|
| `data/` | Generador determinístico del dataset sintético (`--seed 42`) y archivos generados |
| `tools/` | 6 handlers Lambda, esquemas JSON de entrada y salida, envelope, validador, store idempotente, registro |
| `workflow/` | Definición ASL de la state machine (plantilla Terraform) |
| `orchestrator/` | Agente ReAct, router small-first, verificador de cifras, proveedores Bedrock y Ollama, API y CLI |
| `eval/` | 36 tareas con respuesta esperada, runner de KPIs y calificador |
| `infra/bootstrap` | Estado remoto en S3 y rol OIDC para GitHub Actions |
| `infra/terraform` | Lambdas, Step Functions, DynamoDB, SNS, ECR, orquestador, presupuesto |
| `.github/workflows` | `ci.yml` (lint, pruebas, Trivy, Terraform) y `deploy.yml` (OIDC, dos fases, smoke test) |
| `scripts/` | Empaquetado Lambda, modelo de costos, cliente SigV4, generador del catálogo de tools |
| `docs/` | Propuesta, arquitectura, catálogo de tools, KPIs, seguridad, FinOps, runbook, plan, esqueleto del documento, ADRs |

## Mapa rúbrica → repositorio

| # | Componente (pts) | Dónde |
|---|---|---|
| 1 | Caso de uso (10) | `docs/00`, `docs/03`, `docs/08` §1 |
| 2 | Modelo e infraestructura (10) | ADR-001, ADR-004, `orchestrator/app/config.py`, resultados del eval |
| 3 | Patrón ReAct / agentic (10) | `orchestrator/app/agent.py`, `docs/01` §2 |
| 4 | Docker (8) | `Dockerfile`, `.dockerignore`, `docker-compose.yml`, Trivy en `ci.yml` |
| 5 | Tooling serverless (8) | `tools/handlers/`, `infra/terraform/lambdas.tf` |
| 6 | Arquitectura (10) | `docs/01` |
| 7 | Diseño de tools (10) | `tools/schemas/`, `docs/02_catalogo_tools.md` |
| 8 | Workflows (6) | `workflow/`, `infra/terraform/workflow.tf`, ADR-002 |
| 9 | CI/CD (6) | `.github/workflows/` |
| 10 | Costos y performance (7) | `docs/05`, `scripts/cost_model.py` |
| 11 | Observabilidad (7) | Logs JSON, X-Ray, `docs/06` §5 |
| 12 | Documentación (8) | `docs/08_documento_final_esqueleto.md` |

## Datos

Todo el contenido de `data/synthetic/` es ficticio y se genera con `make data`. No contiene información de clientes
ni de empleadores.
