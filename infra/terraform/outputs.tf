output "tool_function_names" {
  value = merge(
    { for k, f in aws_lambda_function.tool : k => f.function_name },
    { run_backup_investigation = aws_lambda_function.investigation.function_name }
  )
}

output "state_machine_arn" {
  value = aws_sfn_state_machine.backup_investigation.arn
}

output "tickets_table" {
  value = aws_dynamodb_table.tickets.name
}

output "notifications_topic_arn" {
  value = aws_sns_topic.notifications.arn
}

output "ecr_repository_url" {
  value = aws_ecr_repository.orchestrator.repository_url
}

output "orchestrator_url" {
  value = local.deploy_orchestrator ? aws_lambda_function_url.orchestrator[0].function_url : ""
}

output "tool_prefix" {
  description = "Valor para OPSCLOUD_TOOL_PREFIX si corres el orquestador en local con OPSCLOUD_TOOL_MODE=lambda."
  value       = local.name_prefix
}

output "orchestrator_image_uri" {
  description = "Imagen desplegada actualmente (el pipeline la reutiliza en la fase 1)."
  value       = var.orchestrator_image_uri
}
