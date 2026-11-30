resource "aws_ecr_repository" "orchestrator" {
  name                 = "${local.name_prefix}-orchestrator"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "orchestrator" {
  repository = aws_ecr_repository.orchestrator.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Conservar las ultimas 10 imagenes"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 10 }
      action       = { type = "expire" }
    }]
  })
}

locals {
  deploy_orchestrator = var.orchestrator_image_uri != ""
  agent_tool_arns = concat(
    [for k, f in aws_lambda_function.tool : f.arn],
    [aws_lambda_function.investigation.arn]
  )
}

resource "aws_iam_role" "orchestrator" {
  name               = "${local.name_prefix}-orchestrator"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "orchestrator_logs" {
  role       = aws_iam_role.orchestrator.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy_attachment" "orchestrator_xray" {
  role       = aws_iam_role.orchestrator.name
  policy_arn = "arn:${data.aws_partition.current.partition}:iam::aws:policy/AWSXRayDaemonWriteAccess"
}

resource "aws_iam_role_policy" "orchestrator" {
  name = "invoke-tools-and-bedrock"
  role = aws_iam_role.orchestrator.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["lambda:InvokeFunction"]
        Resource = local.agent_tool_arns
      },
      {
        # Converse usa el permiso bedrock:InvokeModel. Los inference profiles cross-region requieren
        # permiso sobre el profile y sobre los foundation models de las regiones de destino.
        Effect = "Allow"
        Action = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]
        Resource = [
          "arn:${data.aws_partition.current.partition}:bedrock:*::foundation-model/*",
          "arn:${data.aws_partition.current.partition}:bedrock:*:${local.account_id}:inference-profile/*"
        ]
      }
    ]
  })
}

resource "aws_cloudwatch_log_group" "orchestrator" {
  name              = "/aws/lambda/${local.name_prefix}-orchestrator"
  retention_in_days = var.log_retention_days
}

resource "aws_lambda_function" "orchestrator" {
  count         = local.deploy_orchestrator ? 1 : 0
  function_name = "${local.name_prefix}-orchestrator"
  role          = aws_iam_role.orchestrator.arn
  package_type  = "Image"
  image_uri     = var.orchestrator_image_uri
  architectures = ["x86_64"]
  timeout       = 120
  memory_size   = 1024

  environment {
    variables = {
      OPSCLOUD_PROVIDER            = "bedrock"
      OPSCLOUD_TOOL_MODE           = "lambda"
      OPSCLOUD_TOOL_PREFIX         = local.name_prefix
      BEDROCK_MODEL_SMALL          = var.bedrock_model_small
      BEDROCK_MODEL_LARGE          = var.bedrock_model_large
      AWS_LWA_PORT                 = "8080"
      AWS_LWA_READINESS_CHECK_PATH = "/healthz"
      AWS_LWA_INVOKE_MODE          = "buffered"
      OPSCLOUD_LOCAL_STORE         = "/tmp/opscloud_store.json"
    }
  }

  tracing_config {
    mode = "Active"
  }

  depends_on = [aws_cloudwatch_log_group.orchestrator]
}

resource "aws_lambda_function_url" "orchestrator" {
  count              = local.deploy_orchestrator ? 1 : 0
  function_name      = aws_lambda_function.orchestrator[0].function_name
  authorization_type = "AWS_IAM"
}
