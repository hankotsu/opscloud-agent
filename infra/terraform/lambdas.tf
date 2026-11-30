resource "aws_iam_role" "tool" {
  for_each           = local.tool_functions
  name               = "${local.name_prefix}-${replace(each.key, "_", "-")}"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "tool_logs" {
  for_each   = local.tool_functions
  role       = aws_iam_role.tool[each.key].name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy_attachment" "tool_xray" {
  for_each   = local.tool_functions
  role       = aws_iam_role.tool[each.key].name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/AWSXRayDaemonWriteAccess"
}

# Mínimo privilegio: solo las tools de acción reciben permisos adicionales.
resource "aws_iam_role_policy" "tool_extra" {
  for_each = { for k, v in local.tool_functions : k => v if length(v.extra) > 0 }
  name     = "least-privilege"
  role     = aws_iam_role.tool[each.key].id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = each.value.extra
  })
}

resource "aws_cloudwatch_log_group" "tool" {
  for_each          = local.tool_functions
  name              = "/aws/lambda/${local.name_prefix}-${each.key}"
  retention_in_days = var.log_retention_days
}

resource "aws_lambda_function" "tool" {
  for_each         = local.tool_functions
  function_name    = "${local.name_prefix}-${each.key}"
  role             = aws_iam_role.tool[each.key].arn
  runtime          = "python3.12"
  architectures    = ["arm64"]
  handler          = "tools.handlers.${each.key}.handler"
  filename         = var.lambda_zip_path
  source_code_hash = filebase64sha256(var.lambda_zip_path)
  timeout          = each.value.timeout
  memory_size      = each.value.memory

  environment {
    variables = local.lambda_env
  }

  tracing_config {
    mode = "Active"
  }

  depends_on = [aws_cloudwatch_log_group.tool]
}
