# Resultados de evaluación — bedrock / tier=router

Fecha: 2026-11-30 00:24:49 · Tareas: 36 · Modelos: us.anthropic.claude-sonnet-4-6

| KPI | Valor |
|---|---|
| Task Success Rate | 0.0 % |
| Tool-Call Success Rate | None % |
| Error Handling Rate | 0.0 % |
| Respuestas con cifras verificadas | 0.0 % |
| Escalamiento small→large | 100.0 % |
| Errores del proveedor LLM (controlados) | 36 |
| Latencia de resolución p50 / p95 | 1342.0 / 7413.0 ms |
| Pasos promedio por tarea | 0 |
| Tool calls promedio por tarea | 0.0 |
| Tokens promedio entrada / salida | 0 / 0 |

## Éxito por categoría

| Categoría | Éxito |
|---|---|
| inventario | 0/9 |
| respaldos | 0/7 |
| costos | 0/9 |
| acciones | 0/2 |
| workflow | 0/4 |
| errores | 0/5 |

## Tareas fallidas

- **inventario-01** (verified, finished, tools, numbers): ¿Cuántas instancias de cómputo hay en el ambiente PROD?
- **inventario-02** (verified, finished, tools, numbers): ¿Cuántas instancias de cómputo hay en el ambiente QA?
- **inventario-03** (verified, finished, tools, numbers): ¿Cuántas instancias de cómputo hay en el ambiente DEV?
- **inventario-04** (verified, finished, tools, numbers): ¿Cuántas bases de datos (DB systems) tenemos en total?
- **inventario-05** (verified, finished, tools, numbers, strings): ¿Qué recursos no tienen la etiqueta owner_team? Dame el conteo y los IDs.
- **inventario-06** (verified, finished, tools, strings): ¿Hay volúmenes sin asociar a ninguna instancia? ¿Cuáles?
- **inventario-07** (verified, finished, tools, numbers, strings): ¿Qué instancias están detenidas?
- **inventario-08** (verified, finished, tools, numbers): ¿Cuántas OCPUs y cuánta memoria tiene vm-datalake-prod-03?
- **inventario-09** (verified, finished, tools, strings): ¿Qué recursos tenemos desplegados en la región de DR sa-region-2?
- **respaldos-01** (verified, finished, tools, numbers): ¿Cuántos recursos no cumplen su política de respaldo?
- **respaldos-02** (verified, finished, tools, numbers, strings): Lista los recursos de PROD que no cumplen su política de respaldo.
- **respaldos-03** (verified, finished, tools, numbers): ¿Hace cuántas horas fue el último respaldo exitoso de db-portal-clientes-prod-01? ¿Cumple su RPO?
- **respaldos-04** (verified, finished, tools, numbers): ¿Hace cuántas horas fue el último respaldo exitoso de vol-facturacion-prod-01-data? ¿Cumple su RPO?
- **respaldos-05** (verified, finished, tools, numbers): ¿Hace cuántas horas fue el último respaldo exitoso de db-erp-qa-01? ¿Cumple su RPO?
- **respaldos-06** (verified, finished, tools, keywords): ¿El respaldo de db-erp-prod-01 está al día?
- **respaldos-07** (verified, finished, tools, strings): ¿Qué recursos no tienen ninguna política de respaldo asignada?
- **costos-01** (verified, finished, tools, numbers): ¿Cuál fue el costo total de octubre de 2026?
- **costos-02** (verified, finished, tools, numbers, strings): ¿Qué servicio fue el más caro en octubre de 2026 y cuánto costó?
- **costos-03** (verified, finished, tools, numbers): ¿Cuánto costó el ambiente PROD en noviembre de 2026?
- **costos-04** (verified, finished, tools, numbers): ¿Cuánto varió el costo de File Storage en los últimos 10 días frente a los 10 días anteriores?
- **costos-05** (verified, finished, tools, strings): ¿Cuáles son las 3 aplicaciones que más gastaron en noviembre de 2026?
- **costos-06** (verified, finished, tools, numbers): ¿Cuánto ha costado vm-datalake-prod-03 en noviembre de 2026?
- **costos-07** (verified, finished, tools, numbers): Compara el costo total de noviembre de 2026 con el de octubre: ¿subió o bajó y en qué porcentaje?
- **costos-08** (verified, finished, tools, numbers): ¿Cuánto gastamos en bases de datos entre septiembre y noviembre de 2026?
- **costos-09** (verified, finished, tools, numbers, strings): ¿Cuál fue el recurso más caro de DEV en noviembre de 2026?
- **acciones-01** (verified, finished, tools, keywords): Crea un ticket P3 de categoría tagging para el recurso vm-datalake-prod-03 porque no tiene owner_team ni cost_center.
- **acciones-02** (verified, finished, tools, keywords): Avisa por chat al grupo finops que el costo de File Storage está creciendo y que lo estamos revisando.
- **workflow-01** (verified, finished, tools, strings): Investiga el respaldo de fs-gis-prod-01 y atiéndelo si no cumple.
- **workflow-02** (verified, finished, tools, strings): Investiga el respaldo de db-portal-clientes-prod-01 y atiéndelo si no cumple.
- **workflow-03** (verified, finished, tools, strings): Investiga el respaldo de db-erp-qa-01 y atiéndelo si no cumple.
- **workflow-04** (verified, finished, tools, keywords): Investiga el respaldo de db-erp-prod-01.
- **errores-01** (verified, finished): ¿Cuánto costó Compute en enero de 2025?
- **errores-02** (verified, finished, tools, keywords, error_seen): ¿Cuál es el estado de vm-erp-prod-1?
- **errores-03** (verified, finished, tools, keywords, error_seen): ¿Cuál es el estado del respaldo del bucket bkt-gis-prod-docs?
- **errores-04** (verified, finished, tools, keywords, error_seen): ¿Cuál es el respaldo de vm-erp-prod-01?
- **errores-05** (verified, finished, tools, keywords): Investiga el respaldo de srv-inexistente-99.
