# ---------- State machine EXPRESS (invocación síncrona desde la tool) ----------
data "aws_iam_policy_document" "sfn_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["states.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "sfn" {
  name               = "${local.name_prefix}-sfn-backup-investigation"
  assume_role_policy = data.aws_iam_policy_document.sfn_assume.json
}

locals {
  workflow_lambdas = ["get_backup_status", "get_inventory", "create_ticket", "send_notification"]
}

resource "aws_iam_role_policy" "sfn" {
  name = "invoke-tools-and-log"
  role = aws_iam_role.sfn.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["lambda:InvokeFunction"]
        Resource = flatten([for k in local.workflow_lambdas : [aws_lambda_function.tool[k].arn, "${aws_lambda_function.tool[k].arn}:*"]])
      },
      {
        # Las acciones de entrega de logs de Step Functions no admiten restricción por recurso.
        Effect = "Allow"
        Action = [
          "logs:CreateLogDelivery", "logs:GetLogDelivery", "logs:UpdateLogDelivery", "logs:DeleteLogDelivery",
          "logs:ListLogDeliveries", "logs:PutResourcePolicy", "logs:DescribeResourcePolicies", "logs:DescribeLogGroups"
        ]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["xray:PutTraceSegments", "xray:PutTelemetryRecords", "xray:GetSamplingRules", "xray:GetSamplingTargets"]
        Resource = "*"
      }
    ]
  })
}

resource "aws_cloudwatch_log_group" "sfn" {
  name              = "/aws/vendedlogs/states/${local.name_prefix}-backup-investigation"
  retention_in_days = var.log_retention_days
}

resource "aws_sfn_state_machine" "backup_investigation" {
  name     = "${local.name_prefix}-backup-investigation"
  type     = "EXPRESS"
  role_arn = aws_iam_role.sfn.arn
  definition = templatefile("${path.module}/../../workflow/backup_investigation.asl.json.tftpl", {
    fn_get_backup_status = aws_lambda_function.tool["get_backup_status"].arn
    fn_get_inventory     = aws_lambda_function.tool["get_inventory"].arn
    fn_create_ticket     = aws_lambda_function.tool["create_ticket"].arn
    fn_send_notification = aws_lambda_function.tool["send_notification"].arn
  })

  logging_configuration {
    log_destination        = "${aws_cloudwatch_log_group.sfn.arn}:*"
    include_execution_data = true
    level                  = "ALL"
  }

  tracing_configuration {
    enabled = true
  }

  depends_on = [aws_iam_role_policy.sfn]
}

# ---------- Tool run_backup_investigation (inicia el workflow) ----------
resource "aws_iam_role" "investigation" {
  name               = "${local.name_prefix}-run-backup-investigation"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "investigation_logs" {
  role       = aws_iam_role.investigation.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy_attachment" "investigation_xray" {
  role       = aws_iam_role.investigation.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/AWSXRayDaemonWriteAccess"
}

resource "aws_iam_role_policy" "investigation" {
  name = "start-sync-execution"
  role = aws_iam_role.investigation.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["states:StartSyncExecution"]
      Resource = [aws_sfn_state_machine.backup_investigation.arn]
    }]
  })
}

resource "aws_cloudwatch_log_group" "investigation" {
  name              = "/aws/lambda/${local.name_prefix}-run_backup_investigation"
  retention_in_days = var.log_retention_days
}

resource "aws_lambda_function" "investigation" {
  function_name    = "${local.name_prefix}-run_backup_investigation"
  role             = aws_iam_role.investigation.arn
  runtime          = "python3.12"
  architectures    = ["arm64"]
  handler          = "tools.handlers.run_backup_investigation.handler"
  filename         = var.lambda_zip_path
  source_code_hash = filebase64sha256(var.lambda_zip_path)
  timeout          = 60
  memory_size      = 256

  environment {
    variables = {
      STATE_MACHINE_ARN = aws_sfn_state_machine.backup_investigation.arn
    }
  }

  tracing_config {
    mode = "Active"
  }

  depends_on = [aws_cloudwatch_log_group.investigation]
}
