# Catálogo de tools

> Generado por `scripts/gen_tools_doc.py` desde `tools/schemas/*.json`. No editar a mano.

Todas las tools son funciones AWS Lambda (Python 3.12, arm64) con el mismo **envelope** de respuesta:

```json
{
  "ok": true,
  "data": {
    "...": "..."
  },
  "error": null,
  "meta": {
    "tool": "get_inventory",
    "contract_version": "1.0",
    "as_of": "2026-11-30T12:00:00Z",
    "duration_ms": 1.2
  }
}
```

## Resumen

| Tool | Tipo | Idempotente | Usada por el workflow |
|---|---|---|---|
| `get_inventory` | read | N/A (lectura) | Sí |
| `get_backup_status` | read | N/A (lectura) | Sí |
| `get_cost_breakdown` | read | N/A (lectura) | No |
| `create_ticket` | action | Sí (`idempotency_key`) | Sí |
| `send_notification` | action | Sí (`idempotency_key`) | Sí |
| `run_backup_investigation` | workflow | Sí (clave derivada del recurso y la fecha) | No |

## Códigos de error

| Código | ¿Reintentable? | Significado |
|---|---|---|
| `VALIDATION_ERROR` | No | La entrada no cumple el esquema (o regla de negocio de formato). |
| `NOT_FOUND` | No | El recurso pedido no existe. `details.similar_ids` sugiere IDs parecidos. |
| `NOT_APPLICABLE` | No | La operación no aplica a ese tipo de recurso (p. ej. respaldo de un bucket). |
| `OUT_OF_RANGE` | No | Fechas fuera de la cobertura de datos (`details.coverage`). |
| `CONFLICT` | No | Misma `idempotency_key` reutilizada con contenido distinto. |
| `UPSTREAM_ERROR` | Sí | Falló un servicio del que depende la tool (SNS, Step Functions, Lambda). |
| `INTERNAL` | Sí | Error no controlado dentro de la tool. |

## `get_inventory`

Consulta el inventario de recursos (instancias, volúmenes, bases de datos, file systems, buckets, balanceadores). Filtra por tipo, ambiente, aplicación, región, estado, etiqueta faltante o volúmenes sin asociar; si omites resource_type busca en todos los tipos en una sola llamada. Cada item trae resource_id, type, environment, application, region, state, shape, ocpus, memory_gb, size_gb, storage_gb, attached_to, created_at y tags. Devuelve total_matched (conteo exacto), count_by_type e items.

**Entrada**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `resource_id` | string (long. mín 3; long. máx 80) | No | ID exacto del recurso (ej. vm-erp-prod-01). |
| `resource_type` | string (enum: `compute`, `boot_volume`, `block_volume`, `db_system`, `file_system`, `bucket`, `load_balancer`, `nat_gateway`) | No |  |
| `environment` | string (enum: `PROD`, `QA`, `DEV`) | No |  |
| `application` | string (long. mín 2; long. máx 40) | No |  |
| `region` | string (enum: `sa-region-1`, `sa-region-2`) | No |  |
| `state` | string (enum: `RUNNING`, `STOPPED`, `AVAILABLE`) | No |  |
| `missing_tag` | string (enum: `owner_team`, `cost_center`) | No | Devuelve solo recursos sin esa etiqueta. |
| `unattached_only` | boolean | No | Solo volúmenes sin instancia asociada. |
| `limit` | integer (mín 1; máx 100) | No | Máximo de elementos a devolver (por defecto 25). total_matched siempre trae el conteo completo. |

**Salida (`data`)** — campos garantizados: `total_matched`, `returned`, `truncated`, `filters`, `items`

<details><summary>Esquema para el LLM (lo que recibe en toolConfig)</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "resource_id": {
      "type": "string",
      "minLength": 3,
      "maxLength": 80,
      "description": "ID exacto del recurso (ej. vm-erp-prod-01)."
    },
    "resource_type": {
      "type": "string",
      "enum": [
        "compute",
        "boot_volume",
        "block_volume",
        "db_system",
        "file_system",
        "bucket",
        "load_balancer",
        "nat_gateway"
      ]
    },
    "environment": {
      "type": "string",
      "enum": [
        "PROD",
        "QA",
        "DEV"
      ]
    },
    "application": {
      "type": "string",
      "minLength": 2,
      "maxLength": 40
    },
    "region": {
      "type": "string",
      "enum": [
        "sa-region-1",
        "sa-region-2"
      ]
    },
    "state": {
      "type": "string",
      "enum": [
        "RUNNING",
        "STOPPED",
        "AVAILABLE"
      ]
    },
    "missing_tag": {
      "type": "string",
      "enum": [
        "owner_team",
        "cost_center"
      ],
      "description": "Devuelve solo recursos sin esa etiqueta."
    },
    "unattached_only": {
      "type": "boolean",
      "description": "Solo volúmenes sin instancia asociada."
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100,
      "description": "Máximo de elementos a devolver (por defecto 25). total_matched siempre trae el conteo completo."
    }
  }
}
```

</details>

## `get_backup_status`

Devuelve el estado de respaldos y si cada recurso cumple su RPO/política. Úsala para preguntas de cumplimiento de respaldos; con only_non_compliant=true lista solo los incumplimientos. Devuelve non_compliant_count, count_by_reason (conteo por motivo, p. ej. NO_POLICY) y horas desde el último respaldo exitoso.

**Entrada**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `resource_id` | string (long. mín 3; long. máx 80) | No |  |
| `environment` | string (enum: `PROD`, `QA`, `DEV`) | No |  |
| `application` | string (long. mín 2; long. máx 40) | No |  |
| `only_non_compliant` | boolean | No | Devuelve solo recursos que no cumplen su política/RPO. |
| `limit` | integer (mín 1; máx 100) | No |  |

**Salida (`data`)** — campos garantizados: `as_of`, `total_matched`, `non_compliant_count`, `count_by_reason`, `returned`, `truncated`, `items`

<details><summary>Esquema para el LLM (lo que recibe en toolConfig)</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "properties": {
    "resource_id": {
      "type": "string",
      "minLength": 3,
      "maxLength": 80
    },
    "environment": {
      "type": "string",
      "enum": [
        "PROD",
        "QA",
        "DEV"
      ]
    },
    "application": {
      "type": "string",
      "minLength": 2,
      "maxLength": 40
    },
    "only_non_compliant": {
      "type": "boolean",
      "description": "Devuelve solo recursos que no cumplen su política/RPO."
    },
    "limit": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    }
  }
}
```

</details>

## `get_cost_breakdown`

Calcula costos en USD de un periodo (fechas inclusivas) agrupados por servicio, ambiente, aplicación o recurso, con filtros y comparación opcional contra el periodo anterior. Devuelve total_usd, filas ordenadas de mayor a menor y delta_pct cuando se compara.

**Entrada**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `start_date` | string (formato date) | Sí | Fecha inicial inclusiva YYYY-MM-DD. |
| `end_date` | string (formato date) | Sí | Fecha final inclusiva YYYY-MM-DD. |
| `group_by` | string (enum: `service`, `environment`, `application`, `resource`) | No |  |
| `service` | string (enum: `Compute`, `Block Storage`, `Database`, `File Storage`, `Object Storage`, `Networking`) | No |  |
| `environment` | string (enum: `PROD`, `QA`, `DEV`) | No |  |
| `application` | string (long. mín 2; long. máx 40) | No |  |
| `resource_id` | string (long. mín 3; long. máx 80) | No |  |
| `top_n` | integer (mín 1; máx 50) | No |  |
| `compare_previous_period` | boolean | No | Compara contra el periodo inmediatamente anterior de igual duración. |

**Salida (`data`)** — campos garantizados: `period`, `currency`, `group_by`, `total_usd`, `rows`, `truncated`

<details><summary>Esquema para el LLM (lo que recibe en toolConfig)</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": [
    "start_date",
    "end_date"
  ],
  "properties": {
    "start_date": {
      "type": "string",
      "format": "date",
      "description": "Fecha inicial inclusiva YYYY-MM-DD."
    },
    "end_date": {
      "type": "string",
      "format": "date",
      "description": "Fecha final inclusiva YYYY-MM-DD."
    },
    "group_by": {
      "type": "string",
      "enum": [
        "service",
        "environment",
        "application",
        "resource"
      ]
    },
    "service": {
      "type": "string",
      "enum": [
        "Compute",
        "Block Storage",
        "Database",
        "File Storage",
        "Object Storage",
        "Networking"
      ]
    },
    "environment": {
      "type": "string",
      "enum": [
        "PROD",
        "QA",
        "DEV"
      ]
    },
    "application": {
      "type": "string",
      "minLength": 2,
      "maxLength": 40
    },
    "resource_id": {
      "type": "string",
      "minLength": 3,
      "maxLength": 80
    },
    "top_n": {
      "type": "integer",
      "minimum": 1,
      "maximum": 50
    },
    "compare_previous_period": {
      "type": "boolean",
      "description": "Compara contra el periodo inmediatamente anterior de igual duración."
    }
  }
}
```

</details>

## `create_ticket`

Crea un ticket de operación (idempotente). Úsala solo cuando el usuario pida explícitamente registrar o escalar un problema. Severidad: P1 caída PROD, P2 riesgo alto PROD, P3 no-PROD o medio, P4 informativo.

**Entrada**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `title` | string (long. mín 5; long. máx 120) | Sí |  |
| `description` | string (long. mín 10; long. máx 2000) | Sí |  |
| `severity` | string (enum: `P1`, `P2`, `P3`, `P4`) | Sí | P1 caída total PROD; P2 riesgo alto PROD; P3 no-PROD o riesgo medio; P4 informativo. |
| `category` | string (enum: `backup`, `cost`, `capacity`, `security`, `tagging`, `other`) | No |  |
| `resource_id` | string (long. mín 3; long. máx 80) | No |  |
| `idempotency_key` | string (patrón `^[A-Za-z0-9._:-]{8,128}$`) | Sí (lo completa el orquestador) |  |

**Salida (`data`)** — campos garantizados: `ticket_id`, `status`, `severity`, `created`, `duplicate`, `created_at`

<details><summary>Esquema para el LLM (lo que recibe en toolConfig)</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": [
    "title",
    "description",
    "severity"
  ],
  "properties": {
    "title": {
      "type": "string",
      "minLength": 5,
      "maxLength": 120
    },
    "description": {
      "type": "string",
      "minLength": 10,
      "maxLength": 2000
    },
    "severity": {
      "type": "string",
      "enum": [
        "P1",
        "P2",
        "P3",
        "P4"
      ],
      "description": "P1 caída total PROD; P2 riesgo alto PROD; P3 no-PROD o riesgo medio; P4 informativo."
    },
    "category": {
      "type": "string",
      "enum": [
        "backup",
        "cost",
        "capacity",
        "security",
        "tagging",
        "other"
      ]
    },
    "resource_id": {
      "type": "string",
      "minLength": 3,
      "maxLength": 80
    }
  }
}
```

</details>

## `send_notification`

Envía una notificación a un grupo (ops-oncall, finops, app-owners) por email o chat (idempotente). Úsala solo cuando el usuario pida notificar o avisar.

**Entrada**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `channel` | string (enum: `email`, `chat`) | Sí |  |
| `recipient_group` | string (enum: `ops-oncall`, `finops`, `app-owners`) | Sí |  |
| `subject` | string (long. mín 3; long. máx 100) | Sí |  |
| `body` | string (long. mín 1; long. máx 4000) | Sí |  |
| `idempotency_key` | string (patrón `^[A-Za-z0-9._:-]{8,128}$`) | Sí (lo completa el orquestador) |  |

**Salida (`data`)** — campos garantizados: `message_id`, `delivered`, `duplicate`, `channel`, `recipient_group`

<details><summary>Esquema para el LLM (lo que recibe en toolConfig)</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": [
    "channel",
    "recipient_group",
    "subject",
    "body"
  ],
  "properties": {
    "channel": {
      "type": "string",
      "enum": [
        "email",
        "chat"
      ]
    },
    "recipient_group": {
      "type": "string",
      "enum": [
        "ops-oncall",
        "finops",
        "app-owners"
      ]
    },
    "subject": {
      "type": "string",
      "minLength": 3,
      "maxLength": 100
    },
    "body": {
      "type": "string",
      "minLength": 1,
      "maxLength": 4000
    }
  }
}
```

</details>

## `run_backup_investigation`

Ejecuta el workflow de investigación de respaldo de UN recurso: verifica cumplimiento, enriquece con inventario, clasifica severidad, crea el ticket y notifica a ops-oncall si no cumple. Úsala cuando pidan investigar o atender el respaldo de un recurso concreto.

**Entrada**

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `resource_id` | string (long. mín 3; long. máx 80) | Sí |  |

**Salida (`data`)** — campos garantizados: `resource_id`, `finding`, `summary`, `execution`

<details><summary>Esquema para el LLM (lo que recibe en toolConfig)</summary>

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": [
    "resource_id"
  ],
  "properties": {
    "resource_id": {
      "type": "string",
      "minLength": 3,
      "maxLength": 80
    }
  }
}
```

</details>
