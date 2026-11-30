# Seguridad, identidad y control de acceso

## Gestión de secretos e identidad

| Ámbito | Mecanismo | Secretos en código / repo |
|---|---|---|
| Lambdas → AWS (DynamoDB, SNS, Step Functions, Bedrock) | Rol IAM por función | Ninguno |
| Usuario → Orquestador | Function URL `AWS_IAM` + SigV4 (perfil AWS SSO) | Ninguno |
| GitHub Actions → AWS | OIDC + `sts:AssumeRoleWithWebIdentity` (solo `main` / environment `dev`) | Ninguno |
| Desarrollo local | `aws login` (credenciales temporales del proyecto); `.env` sin secretos en `.gitignore` | Ninguno |
| Estado Terraform | S3 versionado, cifrado SSE, bloqueo de acceso público, lockfile nativo | — |

## Matriz de mínimo privilegio

| Rol | Permisos adicionales a logs/X-Ray | Recurso |
|---|---|---|
| `get-inventory`, `get-backup-status`, `get-cost-breakdown` | Ninguno (solo leen el dataset empaquetado) | — |
| `create-ticket` | `dynamodb:PutItem`, `GetItem` | Tabla `tickets` |
| `send-notification` | `dynamodb:PutItem`, `GetItem`, `UpdateItem`; `sns:Publish` | Tabla `tickets`, tópico SNS |
| `run-backup-investigation` | `states:StartSyncExecution` | Solo la state machine |
| `sfn-backup-investigation` | `lambda:InvokeFunction` | Solo las 4 Lambdas del workflow |
| `orchestrator` | `lambda:InvokeFunction`; `bedrock:InvokeModel*` | Solo las 6 tools; foundation models / inference profiles |

## Riesgos LLM (OWASP Top 10 for LLM Applications) y controles

| Riesgo | Control implementado |
|---|---|
| Prompt injection (directa o indirecta vía datos de tools) | El system prompt declara los resultados de tools como datos, no instrucciones. Las acciones requieren pedido explícito del usuario. Allowlist cerrada de 6 tools con esquemas `additionalProperties: false` |
| Agencia excesiva | Sin tools destructivas. Las acciones son idempotentes y acotadas (ticket, notificación a grupos enumerados). IAM de mínimo privilegio por tool |
| Alucinación / desinformación | Verificador de cifras con autocorrección y escalamiento (ADR-004). Las tools devuelven agregados ya calculados |
| Manejo inseguro de salida | La salida del LLM nunca se ejecuta. Las tools validan toda entrada contra el esquema (`VALIDATION_ERROR`) |
| Consumo ilimitado (denial of wallet) | `max_steps=8`, `maxTokens` configurable, caché de llamadas repetidas, presupuesto AWS con alertas al 80 % y 100 %, logs con 14 días de retención |
| Divulgación de información sensible | Dataset 100 % sintético. Sin PII. SNS y DynamoDB cifrados en reposo |
| Cadena de suministro | Trivy en CI (falla con HIGH/CRITICAL corregibles), escaneo ECR on-push, imágenes slim sin root, dependencias de tools = 0 |

## Seguridad del contenedor

- Build multi-stage, `python:3.12-slim`, usuario sin privilegios `uid 10001`, `HEALTHCHECK`.
- `docker-compose` con `read_only`, `tmpfs /tmp` y `no-new-privileges`.
- Etiquetas de imagen inmutables en ECR (`IMMUTABLE`) con política de retención de 10 imágenes.
