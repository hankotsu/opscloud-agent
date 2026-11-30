# Plan de trabajo — entrega sábado 05/12/2026

Responsable de todas las tareas: Hans Berrocal. Las marcadas como "(Claude)" se pueden pedir como borrador.

| Día | Horas | Tarea | Entregable / evidencia | Estado |
|---|---|---|---|---|
| Mié 25 | 2 | Cuenta AWS, SSO, presupuesto; **solicitar acceso a modelos en Bedrock** | Captura de Model access | Pendiente |
| Mié 25 | — | Enviar propuesta al profesor (`docs/00_propuesta_profesor.md`) | Correo enviado | Pendiente |
| Mié 25 | 0.5 | Crear repo GitHub, subir esqueleto, CI en verde | Badge / run de CI | Pendiente |
| Jue 26 | 2 | Probar el agente con Ollama; ajustar descripciones de tools si el modelo se equivoca | Primer `eval/results/ollama_*.md` | Pendiente |
| Vie 27 | 2 | Bootstrap Terraform + variables de GitHub; `terraform apply` fase 1 | Lambdas y SFN en consola | Pendiente |
| Sáb 28 | 8 | Orquestador contra Lambdas y Bedrock; pipeline completo; Trivy en verde; Function URL | Run de deploy en verde; trazas X-Ray | Pendiente |
| Dom 29 | 7 | Corridas del eval: small, large y router (Bedrock) más línea base Ollama | 4–5 `.md` de resultados | Pendiente |
| **Dom 29** | — | **Punto de control:** si el despliegue de punta a punta no funciona, recortar el eval a unas 20 tareas | — | — |
| Lun 30 | 2 | Completar `pricing.json` con precios oficiales; `cost_model.py` | Tabla de costos | Pendiente |
| Mar 01 | 2 | Capturas de observabilidad (X-Ray, Logs Insights, ejecuciones SFN) | Carpeta `docs/evidencias/` | Pendiente |
| Mié 02 | 2 | Documento final, secciones 1–6 (Claude: borrador desde los docs del repo) | Borrador | Pendiente |
| Jue 03 | 2 | Documento final, secciones 7–12, guías de usuario y administrador, tablas de resultados | Documento de 20–25 págs | Pendiente |
| Vie 04 | 2 | Revisión contra la rúbrica; ensayo de demo; congelar el tag `v1.0` | Release `v1.0` | Pendiente |
| Sáb 05 | — | Colchón / entrega | — | — |

## Riesgos

| Riesgo | Mitigación |
|---|---|
| Demora del acceso a Claude en Bedrock | Tier small con Amazon Nova (sin formulario); Ollama para desarrollar; cambiar `BEDROCK_MODEL_LARGE` sin tocar código |
| Incidente laboral el fin de semana 28–29 | El punto de control del domingo recorta alcance, no cambia de proyecto |
| `terraform fmt -check` falla en CI | Correr `make fmt` una vez en local antes del primer push |
| Docker en Windows | Usar WSL2 o dejar el build al pipeline de GitHub (corre en Linux) |
