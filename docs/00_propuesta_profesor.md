# Propuesta de proyecto final — listo para enviar

**Asunto:** Propuesta Proyecto Final — P3 Agentes con Serverless y Tools — Hans Berrocal

---

Estimado profesor Andrés:

Le comparto mi propuesta para el proyecto final del curso Diseño de Infraestructura Escalable. Tomo el **Proyecto 3 —
Arquitectura de Agentes con Serverless y Tools** y lo aplico a un caso de soporte de operaciones cloud.

**Título:** OpsCloud Agent — agente de operaciones cloud con tools serverless y cifras verificadas

**Descripción corta:** Es un agente ReAct que atiende consultas y tareas de operación sobre una nube **100 %
sintética** de una empresa ficticia. Las consultas cubren inventario, cumplimiento de respaldos (RPO) y costos por
servicio, ambiente o aplicación; las tareas, la creación de tickets y el envío de notificaciones. Cada tool es una
**AWS Lambda** con contrato JSON, códigos de error e idempotencia. La investigación de un respaldo no conforme es un
workflow de **AWS Step Functions** con reintentos y manejo de errores, que crea el ticket y notifica a guardia. La
inferencia usa **Amazon Bedrock** (Converse API) con un router *small-first* que escala a un modelo mayor cuando hace
falta. Como guardrail, ninguna cifra de la respuesta puede salir del modelo: el orquestador verifica que cada número
provenga de una tool.

**Alcance técnico:**
- 6 tools serverless (Lambda, Python 3.12) y un workflow en Step Functions.
- Orquestador en contenedor (FastAPI) desplegado en Lambda.
- DynamoDB para tickets e idempotencia; SNS para notificaciones.
- IaC con Terraform; CI/CD en GitHub Actions con OIDC, sin claves en el código.
- Observabilidad con CloudWatch y X-Ray.
- Comparación de modelo pequeño contra grande, incluido Ollama local como línea base.

**KPIs** sobre un set de unas 36 tareas con respuesta esperada:
- Task Success Rate
- Tool-Call Success Rate
- Latencia de resolución p50/p95
- Pasos promedio por tarea
- Tasa de errores manejados correctamente
- Costo por tarea y por 1k tokens

Todo el desarrollo usa datos ficticios generados por script; no involucra información de clientes ni de empleadores.

Quedo atento a su aprobación o a cualquier ajuste.

Saludos cordiales,
Hans Berrocal Carranza
