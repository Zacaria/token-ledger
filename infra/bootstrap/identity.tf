# An AWS account may already share its GitHub OIDC provider across repositories.
variable "github_oidc_provider_arn" {
  type        = string
  default     = null
  description = "Existing account-level GitHub Actions OIDC provider ARN."
}
variable "release_identities" {
  type = map(object({
    subject               = string
    permission_policy_arn = string
  }))
  default     = {}
  description = "Exact environment OIDC subjects and account-approved deployment policies."
  validation {
    condition = alltrue([for env, identity in var.release_identities :
      contains(["preproduction", "production"], env) && endswith(identity.subject, ":environment:${env}")
    ])
    error_message = "Use an environment-scoped subject for each release role."
  }
}
resource "aws_iam_role" "release" {
  for_each = var.release_identities
  name     = "token-ledger-release-${each.key}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17", Statement = [{
      Effect    = "Allow", Action = "sts:AssumeRoleWithWebIdentity",
      Principal = { Federated = var.github_oidc_provider_arn },
      Condition = { StringEquals = {
        "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com",
        "token.actions.githubusercontent.com:sub" = each.value.subject
      } }
    }]
  })
  lifecycle {
    precondition {
      condition     = var.github_oidc_provider_arn != null
      error_message = "Supply the account's GitHub OIDC provider ARN."
    }
  }
}
resource "aws_iam_role_policy_attachment" "release" {
  for_each   = var.release_identities
  role       = aws_iam_role.release[each.key].name
  policy_arn = each.value.permission_policy_arn
}
output "release_roles" { value = { for env, role in aws_iam_role.release : env => role.arn } }
