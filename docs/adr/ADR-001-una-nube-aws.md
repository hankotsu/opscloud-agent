# ADR-001 · Una sola nube (AWS) para tools, workflow e inferencia

- **Estado:** Aceptado
- **Contexto:** El P3 exige tools serverless reales, un workflow multi-paso, CI/CD y observabilidad. Hay unos
  10 días de plazo y un solo desarrollador. Hacerlo multinube duplicaría IaC, identidades y pipelines sin sumar
  puntos en la rúbrica del P3.
- **Decisión:** Usar AWS para todo: Lambda, Step Functions, DynamoDB, SNS, Bedrock, CloudWatch y X-Ray. El proveedor
  LLM queda detrás de una interfaz (`LLMProvider`) con Ollama como alternativa local.
- **Alternativas:**
  - Azure (Functions, Durable Functions y Azure OpenAI): equivalente, pero Durable Functions agrega más código propio.
  - Multinube: descartada por alcance.
- **Consecuencias:** Un solo plano de IAM y de logs, y trazabilidad de punta a punta con X-Ray. El riesgo es la
  dependencia del acceso a modelos en Bedrock. Se mitiga con un tier small de Amazon Nova, que no requiere el
  formulario de caso de uso de Anthropic, y con Ollama local para el desarrollo.
