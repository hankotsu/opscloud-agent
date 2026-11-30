data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  name_prefix = "${var.project}-${var.environment}"
  account_id  = data.aws_caller_identity.current.account_id

  tags = {
    project     = var.project
    environment = var.environment
    managed_by  = "terraform"
    data        = "synthetic"
    course      = "BSG-Diseno-Infraestructura-Escalable-P3"
  }

  # Tools invocadas por el agente y/o por el workflow. run_backup_investigation se define aparte
  # (workflow.tf) porque depende del ARN de la state machine, que a su vez depende de estas Lambdas.
  tool_functions = {
    get_inventory = {
      timeout = 10
      memory  = 256
      extra   = []
    }
    get_backup_status = {
      timeout = 10
      memory  = 256
      extra   = []
    }
    get_cost_breakdown = {
      timeout = 15
      memory  = 512
      extra   = []
    }
    create_ticket = {
      timeout = 10
      memory  = 256
      extra = [{
        Effect   = "Allow"
        Action   = ["dynamodb:PutItem", "dynamodb:GetItem"]
        Resource = [aws_dynamodb_table.tickets.arn]
      }]
    }
    send_notification = {
      timeout = 10
      memory  = 256
      extra = [
        {
          Effect   = "Allow"
          Action   = ["dynamodb:PutItem", "dynamodb:GetItem", "dynamodb:UpdateItem"]
          Resource = [aws_dynamodb_table.tickets.arn]
        },
        {
          Effect   = "Allow"
          Action   = ["sns:Publish"]
          Resource = [aws_sns_topic.notifications.arn]
        }
      ]
    }
  }

  lambda_env = {
    TICKETS_TABLE    = aws_dynamodb_table.tickets.name
    NOTIFY_TOPIC_ARN = aws_sns_topic.notifications.arn
  }
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}
