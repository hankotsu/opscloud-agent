# Runbook de despliegue (guía de administrador)

## 0. Prerrequisitos (día 1, unos 30 min)

1. **Cuenta AWS (nueva experiencia, proyecto "Hold My Coffee")**: plan Paid con *spend limit* de 40 USD sin
   controles anticipados; créditos del Free Tier conservados. **Región principal `us-east-2`**: los servicios
   regionales fuera de ella están denegados (la inferencia cross-region `us.` de Bedrock sí funciona).
   No activar "advanced features".
2. **Presupuesto:** se crea por Terraform si defines `budget_email`. También conviene crear uno manual en Billing
   el primer día.
3. **Modelos en Bedrock** (probados el 29/11/2026 desde `us-east-2` con perfiles de inferencia `us.`):
   - Disponibles: Nova 2 Lite (small), Claude Sonnet 4.6 (large), Claude Haiku 4.5, Claude Opus 4.6, Nova Pro.
   - **No disponibles para esta cuenta:** Claude 5.5 y OpenAI ("not available for this account"); Claude Sonnet 4.5
     y Llama 4 Maverick (legacy); Nova Premier (fin de vida). Se documenta como restricción en la sección de riesgos.
   - Para los modelos de Anthropic se envió el formulario de caso de uso una vez, desde el Playground.
4. **Herramientas locales:** Python 3.12, Terraform 1.10 o superior, AWS CLI v2, Docker, Git y Ollama.

```powershell
aws --version                         # >= 2.32 (aws login)
aws login --profile opscloud-dev      # navegador → elegir el proyecto; región us-east-2
$env:AWS_PROFILE = "opscloud-dev"
aws sts get-caller-identity           # rol AccountFullAccessRole del proyecto
```

## 1. Desarrollo local (sin AWS)

```bash
make install && . .venv/bin/activate
make test                                   # 72 pruebas
ollama pull qwen2.5:3b
make ask Q="¿Qué recursos de PROD no cumplen su política de respaldo?"
make run                                    # API en http://localhost:8080/docs
```

## 2. Bootstrap (una vez)

```bash
cd infra/bootstrap
terraform init
terraform apply -var 'github_repo=hankotsu/opscloud-agent'
# Salidas: state_bucket, deploy_role_arn
```

En GitHub: Settings > Environments > crear `dev`. Luego Settings > Secrets and variables > **Variables**:
`AWS_REGION=us-east-2`, `AWS_DEPLOY_ROLE_ARN=<salida>`, `TF_STATE_BUCKET=<salida>`, `BUDGET_EMAIL=<tu correo>`.

## 3. Primer despliegue manual (recomendado para validar)

```bash
make zip
cd infra/terraform
cp backend.hcl.example backend.hcl            # completar bucket
cp terraform.tfvars.example terraform.tfvars  # completar budget_email
terraform init -backend-config=backend.hcl
terraform apply                               # fase 1: tools, workflow, DynamoDB, SNS, ECR

# Probar las tools y el workflow desplegados
aws lambda invoke --function-name opscloud-dev-run_backup_investigation \
  --cli-binary-format raw-in-base64-out --payload '{"resource_id":"fs-gis-prod-01"}' /dev/stdout

# Orquestador local contra las Lambdas reales y Bedrock
OPSCLOUD_PROVIDER=bedrock OPSCLOUD_TOOL_MODE=lambda python -m orchestrator.cli "Investiga el respaldo de fs-gis-prod-01"
```

## 4. Despliegue continuo

Un `git push` a `main` dispara `deploy.yml`, que ejecuta: pruebas → fase 1 → build y push de la imagen →
fase 2 (Lambda del orquestador y Function URL) → smoke test.

```bash
URL=$(terraform -chdir=infra/terraform output -raw orchestrator_url)
python scripts/ask_remote.py "$URL" "¿Cuánto costó el ambiente PROD en noviembre de 2026?"
```

## 5. Operación y observabilidad

| Qué ver | Dónde |
|---|---|
| Trazas de extremo a extremo (orquestador → tools → workflow) | X-Ray > Trace map |
| Pasos del agente, tools usadas, latencia y tokens por ejecución | CloudWatch Logs `/aws/lambda/opscloud-dev-orchestrator` (`event=agent_run`, `agent_tool_call`) |
| Latencia y errores por tool | Logs de cada tool (`event=tool_call`), métricas Lambda Duration/Errors/Throttles |
| Ejecuciones del workflow | `/aws/vendedlogs/states/opscloud-dev-backup-investigation` |

Consulta de Logs Insights (latencia y errores por tool):

```
fields @timestamp, tool, ok, error_code, duration_ms
| filter event = "tool_call"
| stats count() as llamadas, avg(duration_ms) as ms_prom, sum(ok = 0) as errores by tool
```

## 6. Alta disponibilidad y recuperación

- **Multi-AZ por diseño:** Lambda, Step Functions, DynamoDB y SNS son regionales y multi-AZ.
- **Datos:** DynamoDB con PITR (restauración a cualquier segundo de los últimos 35 días). El dataset está versionado
  en Git y se reproduce con `--seed 42`.
- **Reconstrucción total:** toda la infraestructura es Terraform. RTO estimado: lo que tarde un
  `terraform apply` más el pipeline. RPO de tickets: el de PITR.
- **DR regional (no implementado, documentado):** desplegar el mismo stack en una segunda región (`var.region`) y
  convertir la tabla en Global Table. Bedrock cross-region inference ya distribuye la inferencia entre regiones.

## 7. Limpieza

```bash
terraform -chdir=infra/terraform destroy
terraform -chdir=infra/bootstrap destroy      # al final; vaciar antes el bucket versionado
```
