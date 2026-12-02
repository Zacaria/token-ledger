resource "aws_db_subnet_group" "app" {
  name       = local.name
  subnet_ids = aws_subnet.private[*].id
}
resource "aws_db_instance" "app" {
  identifier                  = local.name
  engine                      = "postgres"
  engine_version              = "16"
  instance_class              = "db.t4g.micro"
  allocated_storage           = 20
  max_allocated_storage       = 100
  storage_encrypted           = true
  db_name                     = "ledger"
  username                    = "ledger_admin"
  manage_master_user_password = true
  db_subnet_group_name        = aws_db_subnet_group.app.name
  vpc_security_group_ids      = [aws_security_group.db.id]
  publicly_accessible         = false
  multi_az                    = local.prod
  backup_retention_period     = local.prod ? 14 : 3
  deletion_protection         = true
  skip_final_snapshot         = false
  final_snapshot_identifier   = "${local.name}-final"
  lifecycle { prevent_destroy = true }
}
resource "random_password" "runtime" {
  length  = 48
  special = false
}
resource "random_password" "django" {
  length  = 64
  special = false
}
resource "aws_secretsmanager_secret" "app" { name = "${local.name}/runtime" }
resource "aws_secretsmanager_secret_version" "app" {
  secret_id = aws_secretsmanager_secret.app.id
  secret_string = jsonencode({
    django_key = random_password.django.result
    password   = random_password.runtime.result
  })
}
