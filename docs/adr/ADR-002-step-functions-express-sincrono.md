# ADR-002 · Step Functions EXPRESS invocado en modo síncrono

- **Estado:** Aceptado
- **Contexto:** La investigación de respaldo encadena 4 Lambdas y dura segundos. El agente necesita el resultado
  en la misma interacción para responder.
- **Decisión:** Usar una state machine `EXPRESS` invocada con `StartSyncExecution` desde la tool
  `run_backup_investigation`. Logging nivel ALL con datos de ejecución y tracing activo.
- **Alternativas:**
  - STANDARD + polling: el agente necesitaría una tool extra de estado y más pasos ReAct, con más tokens y
    más latencia.
  - Durable Functions: implica cambiar de nube.
- **Consecuencias:** El agente usa una sola tool y un solo paso. El costo por ejecución es muy bajo. Las ejecuciones
  se auditan en CloudWatch Logs (EXPRESS no guarda historial visual de 90 días como STANDARD). Límite de 5 minutos
  por ejecución, de sobra para este caso.
