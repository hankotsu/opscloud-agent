variable "project" {
  description = "Prefijo de nombres de recursos."
  type        = string
  default     = "opscloud"
}

variable "environment" {
  description = "Ambiente del despliegue."
  type        = string
  default     = "dev"
}

variable "region" {
  description = "Región AWS (debe tener Bedrock habilitado para los modelos elegidos)."
  type        = string
  default     = "us-east-2"
}

variable "lambda_zip_path" {
  description = "Zip de las tools generado por scripts/build_lambda_zip.py."
  type        = string
  default     = "../../build/lambda_tools.zip"
}

variable "orchestrator_image_uri" {
  description = "URI de la imagen del orquestador en ECR. Vacío = no se despliega la Lambda del orquestador."
  type        = string
  default     = ""
}

variable "bedrock_model_small" {
  description = "Model ID o inference profile del tier small (verificar en Bedrock > Model catalog)."
  type        = string
  default     = "us.amazon.nova-2-lite-v1:0"
}

variable "bedrock_model_large" {
  description = "Model ID o inference profile del tier large (verificar en Bedrock > Model catalog)."
  type        = string
  default     = "us.anthropic.claude-sonnet-4-6"
}

variable "log_retention_days" {
  description = "Retención de logs en CloudWatch."
  type        = number
  default     = 14
}

variable "notification_email" {
  description = "Email suscrito al tópico SNS de notificaciones (opcional; requiere confirmar la suscripción)."
  type        = string
  default     = ""
}

variable "budget_limit_usd" {
  description = "Límite mensual del presupuesto de la cuenta."
  type        = number
  default     = 20
}

variable "budget_email" {
  description = "Email para alertas de presupuesto (vacío = no crear presupuesto)."
  type        = string
  default     = ""
}
