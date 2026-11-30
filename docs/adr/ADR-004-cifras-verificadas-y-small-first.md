# ADR-004 · Cifras verificadas + router small-first con escalamiento

- **Estado:** Aceptado
- **Contexto:** En operación y FinOps, una cifra inventada es peor que no responder. También se quiere reducir el
  costo usando un modelo barato por defecto.
- **Decisión:**
  1. Un verificador determinístico (`orchestrator/app/verifier.py`) extrae las cifras de la respuesta y exige que
     cada una aparezca, con tolerancia de redondeo, en los resultados de las tools o en la pregunta. Ignora IDs,
     fechas, severidades y marcadores de lista.
  2. Si falla, se pide **una autocorrección** al mismo modelo.
  3. Si vuelve a fallar o se agotan los pasos con el tier `small`, **escala** al tier `large` (patrón cascade).
  4. Un router heurístico envía directo a `large` las consultas complejas (comparar, explicar causa, planificar).
- **Trade-offs:**
  - El verificador no detecta una cifra real atribuida al concepto equivocado. Se mitiga con las tareas del eval,
    que comparan contra el valor esperado.
  - Un conjunto de cifras fuente muy grande baja la sensibilidad. Por eso las tools devuelven agregados, no filas
    crudas.
- **Consecuencias:** El costo baja cuando la mayoría de las consultas resuelve en `small`, lo que se mide con
  `escalation_rate`. La latencia sube solo en los casos escalados.
