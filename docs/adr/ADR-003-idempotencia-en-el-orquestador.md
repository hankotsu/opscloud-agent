# ADR-003 · La idempotencia la garantiza el orquestador, no el LLM

- **Estado:** Aceptado
- **Contexto:** Las tools de acción (`create_ticket` y `send_notification`) no deben duplicar efectos si el
  modelo repite una llamada, si el agente escala de tier o si Step Functions reintenta.
- **Decisión:**
  - El contrato de la Lambda exige `idempotency_key`, pero el esquema que ve el LLM no lo incluye
    (`x-orchestrator-filled`).
  - El orquestador deriva la clave de forma determinística: `sha256(tool + argumentos canónicos)`.
  - En el workflow la clave se arma como `bkinv-<recurso>-<fecha>`.
  - DynamoDB aplica `PutItem` con `attribute_not_exists(pk)`.
  - Si la misma clave llega con contenido distinto, la tool devuelve `CONFLICT`.
- **Consecuencias:** El LLM no puede romper la idempotencia ni inventar claves. Dos pedidos idénticos generan
  un solo ticket. Las notificaciones guardan su estado (`PENDING`/`SENT`) para reintentar solo si la entrega
  previa falló.
