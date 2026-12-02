mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = { names = ["eu-west-1a", "eu-west-1b"] }
  }
}
mock_provider "random" {}
variables {
  release_sha = "1111111111111111111111111111111111111111"
  image       = "123456789012.dkr.ecr.eu-west-1.amazonaws.com/token-ledger@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  hostname    = "ledger.example.org"
  zone_id     = "Z000000EXAMPLE"
}
run "preproduction" {
  command = plan
  variables { environment = "preproduction" }
  assert {
    condition     = aws_ecs_service.app.desired_count == 1 && length(aws_nat_gateway.app) == 1 && !aws_db_instance.app.publicly_accessible
    error_message = "Preproduction needs one task, private PostgreSQL and a single NAT gateway."
  }
}
run "production" {
  command = plan
  variables { environment = "production" }
  assert {
    condition     = aws_db_instance.app.multi_az && aws_db_instance.app.deletion_protection && aws_ecs_service.app.desired_count == 2 && aws_ecs_service.app.deployment_circuit_breaker[0].rollback
    error_message = "Production requires redundant tasks, protected Multi-AZ storage and ECS rollback."
  }
}
