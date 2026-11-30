# Arquitectura — OpsCloud Agent

Agente ReAct que responde y actúa sobre la operación de una nube **100 % sintética** (Nimbus Andes S.A.C., ficticia).
Usa tools serverless (AWS Lambda), un workflow de Step Functions y modelos gestionados en Amazon Bedrock. Su
regla central es que **toda cifra de una respuesta debe venir de una tool**.

## 1. Vista lógica

```mermaid
flowchart LR
  U[Usuario<br/>CLI / API / curl] -->|HTTPS + SigV4| FURL[Lambda Function URL<br/>auth AWS_IAM]
  FURL --> ORCH[Orquestador ReAct<br/>FastAPI en Lambda container<br/>Lambda Web Adapter]
  ORCH -->|Converse API + toolConfig| BR[(Amazon Bedrock<br/>small: Nova 2 Lite<br/>large: Claude Sonnet 4.6)]
  ORCH -->|lambda:InvokeFunction| T1[get_inventory]
  ORCH --> T2[get_backup_status]
  ORCH --> T3[get_cost_breakdown]
  ORCH --> T4[create_ticket]
  ORCH --> T5[send_notification]
  ORCH --> T6[run_backup_investigation]
  T6 -->|StartSyncExecution| SFN{{Step Functions EXPRESS<br/>backup-investigation}}
  SFN --> T2 & T1 & T4 & T5
  T4 & T5 --> DDB[(DynamoDB<br/>tickets + idempotencia<br/>PITR)]
  T5 --> SNS[[SNS cifrado<br/>notificaciones]]
  T1 & T2 & T3 -.lee.-> DS[(Dataset sintético<br/>empaquetado en la Lambda)]
  subgraph Observabilidad
    CW[CloudWatch Logs<br/>JSON estructurado]
    XR[X-Ray<br/>trazas activas]
  end
  ORCH & T1 & T2 & T3 & T4 & T5 & T6 & SFN -.-> CW & XR
```

| Componente | Servicio | Por qué |
|---|---|---|
| Orquestador | Lambda (imagen de contenedor) + Function URL | La misma imagen corre en local y en Lambda; no hay servidores que administrar; escala por concurrencia |
| Tools | 6 Lambdas Python 3.12 arm64, sin dependencias | Contrato JSON validado, arranque en frío corto y más barato en arm64 |
| Workflow | Step Functions **EXPRESS** síncrono | Duración de segundos, costo por ejecución bajo y respuesta directa a la tool (ADR-002) |
| Estado | DynamoDB on-demand + PITR | La escritura condicional garantiza idempotencia atómica; PITR cubre DR |
| Notificación | SNS cifrado con KMS administrado | Desacopla canal (email/chat) y destinatarios |
| LLM | Bedrock Converse API | Un mismo código para varios modelos; tool use nativo; IAM en lugar de API keys |

## 2. Flujo ReAct (secuencia)

```mermaid
sequenceDiagram
  autonumber
  participant U as Usuario
  participant O as Orquestador
  participant R as Router small-first
  participant M as LLM (Bedrock)
  participant T as Tools (Lambda)
  participant V as Verificador de cifras
  U->>O: pregunta
  O->>R: complejidad estimada
  R-->>O: tier = small | large
  loop máx. 8 pasos
    O->>M: system + mensajes + tool specs
    alt el modelo pide tools
      M-->>O: toolUse(name, args)
      O->>O: completa idempotency_key / caché de llamadas repetidas
      O->>T: invoke(args)
      T-->>O: envelope {ok, data|error, meta}
      O->>M: toolResult (status success|error)
    else respuesta final
      M-->>O: texto
      O->>V: ¿cada cifra está en los resultados de las tools?
      alt verificada
        V-->>O: ok
      else cifras no verificadas (1.ª vez)
        O->>M: "corrige usando solo cifras de las tools"
      end
    end
  end
  opt small no verificó o se agotaron los pasos
    O->>M: reintento completo con tier large (escalamiento)
  end
  O-->>U: respuesta + trazas (tools, latencias, tokens, verificado)
```

**Mecanismo de decisión.** El modelo elige la tool con las descripciones del registro (`tools/registry.py`) y los
esquemas JSON que ve en `toolConfig`. El orquestador no decide qué tool usar, solo:

1. valida que la tool exista;
2. completa los campos de control (`idempotency_key`);
3. evita llamadas duplicadas idénticas dentro de una ejecución (caché);
4. devuelve **siempre** un envelope, incluso cuando falla la invocación.

**Manejo del contexto.** Cada ejecución arranca sin memoria entre preguntas (stateless). Las tools devuelven datos
compactos: los conteos completos van en `total_matched`, los listados tienen `limit` y `truncated`, y los costos
llegan ya agregados. Así el contexto se mantiene acotado y el modelo no tiene que sumar.

## 3. Workflow `backup-investigation`

```mermaid
stateDiagram-v2
  [*] --> GetBackupStatus
  GetBackupStatus --> BackupLookupOk
  GetBackupStatus --> WorkflowFailed: Catch tras 3 reintentos
  BackupLookupOk --> NotEvaluable: ok=false (NOT_FOUND / NOT_APPLICABLE)
  BackupLookupOk --> IsCompliant
  IsCompliant --> Compliant: compliant=true
  IsCompliant --> GetInventory: no cumple
  GetInventory --> ClassifySeverity
  ClassifySeverity --> SeverityP2: PROD
  ClassifySeverity --> SeverityP3: QA / DEV
  SeverityP2 --> CreateTicket
  SeverityP3 --> CreateTicket
  CreateTicket --> TicketOk
  TicketOk --> TicketRejected: ok=false
  TicketOk --> Notify
  Notify --> BuildResult
  Notify --> BuildResultNotNotified: Catch (la notificación no bloquea)
  NotEvaluable --> [*]
  Compliant --> [*]
  BuildResult --> [*]
  BuildResultNotNotified --> [*]
  TicketRejected --> [*]
  WorkflowFailed --> [*]
```

- **Reintentos:** cada Task reintenta errores transitorios de Lambda 3 veces, con backoff exponencial ×2 y jitter FULL.
- **Errores:** `Catch` va a `WorkflowFailed`, y la tool lo traduce a `UPSTREAM_ERROR` para el agente. Si falla la
  notificación, el ticket se conserva y se informa `notified=false`.
- **Idempotencia:** la clave es `bkinv-<recurso>-<fecha>`. Investigar dos veces el mismo día devuelve el mismo ticket,
  con `ticket_duplicate=true`.
- **Espejo local:** `tools/common/local_workflow.py` replica la lógica para desarrollar y evaluar sin AWS.
  `tests/test_workflow.py` valida la estructura del ASL y los caminos de decisión.

## 4. Despliegue

```mermaid
flowchart LR
  DEV[git push main] --> CI[GitHub Actions ci.yml<br/>ruff · pytest · Trivy · terraform validate]
  DEV --> CD[deploy.yml<br/>OIDC → rol opscloud-github-deploy]
  CD --> F1[Fase 1: terraform apply<br/>tools · SFN · DynamoDB · SNS · ECR]
  F1 --> IMG[docker build/push → ECR]
  IMG --> F2[Fase 2: terraform apply<br/>Lambda orquestador + Function URL]
  F2 --> SMOKE[Smoke test: invoke tools y workflow]
  TF[(Estado Terraform<br/>S3 versionado + lockfile)] --- F1 & F2
```
