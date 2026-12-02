resource "aws_ecs_cluster" "app" { name = local.name }
resource "aws_cloudwatch_log_group" "app" {
  name              = "/ecs/${local.name}"
  retention_in_days = local.prod ? 30 : 7
}
resource "aws_iam_role" "execution" {
  name = "${local.name}-execution"
  assume_role_policy = jsonencode({
    Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "ecs-tasks.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}
resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}
resource "aws_iam_role_policy" "secrets" {
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17", Statement = [{
      Effect   = "Allow", Action = ["secretsmanager:GetSecretValue"],
      Resource = [aws_secretsmanager_secret.app.arn, aws_db_instance.app.master_user_secret[0].secret_arn]
    }]
  })
}
locals {
  schema = "ledger_${var.release_sha}"
  common_env = [
    { name = "APP_ENV", value = var.environment },
    { name = "ALLOWED_HOSTS", value = var.hostname },
    { name = "RELEASE_SCHEMA", value = local.schema },
    { name = "DB_HOST", value = aws_db_instance.app.address },
    { name = "DB_SSLMODE", value = "require" }
  ]
  runtime_password = "${aws_secretsmanager_secret.app.arn}:password::"
  django_key       = { name = "DJANGO_SECRET_KEY", valueFrom = "${aws_secretsmanager_secret.app.arn}:django_key::" }
  logging = {
    logDriver = "awslogs", options = {
      awslogs-group = aws_cloudwatch_log_group.app.name, awslogs-region = var.region, awslogs-stream-prefix = "ecs"
    }
  }
}
resource "aws_ecs_task_definition" "app" {
  family                   = local.name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "512"
  memory                   = "1024"
  execution_role_arn       = aws_iam_role.execution.arn
  container_definitions = jsonencode([
    {
      name        = "migrate", image = var.image, essential = false, command = ["python", "migrate.py"],
      environment = concat(local.common_env, [{ name = "DB_USER", value = aws_db_instance.app.username }]),
      secrets = [local.django_key, { name = "DB_PASSWORD", valueFrom = "${aws_db_instance.app.master_user_secret[0].secret_arn}:password::" },
      { name = "RUNTIME_PASSWORD", valueFrom = local.runtime_password }], logConfiguration = local.logging
    },
    {
      name         = "web", image = var.image, essential = true,
      command      = ["gunicorn", "ledger.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-"],
      dependsOn    = [{ containerName = "migrate", condition = "SUCCESS" }],
      environment  = concat(local.common_env, [{ name = "DB_USER", value = "${local.schema}_web" }]),
      secrets      = [local.django_key, { name = "DB_PASSWORD", valueFrom = local.runtime_password }],
      portMappings = [{ containerPort = 8000, protocol = "tcp" }], logConfiguration = local.logging
    }
  ])
}
resource "aws_ecs_service" "app" {
  name                              = local.name
  cluster                           = aws_ecs_cluster.app.id
  task_definition                   = aws_ecs_task_definition.app.arn
  desired_count                     = local.prod ? 2 : 1
  launch_type                       = "FARGATE"
  platform_version                  = "1.4.0"
  wait_for_steady_state             = true
  health_check_grace_period_seconds = 90
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
  network_configuration {
    subnets         = aws_subnet.private[*].id
    security_groups = [aws_security_group.task.id]
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.app.arn
    container_name   = "web"
    container_port   = 8000
  }
  depends_on = [aws_lb_listener.https, aws_route_table_association.private, aws_secretsmanager_secret_version.app, aws_iam_role_policy_attachment.execution, aws_iam_role_policy.secrets]
}
output "task_definition" { value = aws_ecs_task_definition.app.arn }
output "url" { value = "https://${var.hostname}" }
