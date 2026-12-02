terraform {
  required_version = ">= 1.7, < 2.0"
  backend "s3" {}
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 5.100" }
    random = { source = "hashicorp/random", version = "~> 3.7" }
  }
}
provider "aws" {
  region = var.region
  default_tags { tags = { Application = "token-ledger", Environment = var.environment } }
}
variable "region" { default = "eu-west-1" }
variable "environment" {
  type = string
  validation {
    condition     = contains(["preproduction", "production"], var.environment)
    error_message = "Choose preproduction or production."
  }
}
variable "release_sha" {
  type = string
  validation {
    condition     = can(regex("^[a-f0-9]{40}$", var.release_sha))
    error_message = "Use the full commit SHA."
  }
}
variable "image" {
  type = string
  validation {
    condition     = can(regex("@sha256:[a-f0-9]{64}$", var.image))
    error_message = "Use an image pinned by digest."
  }
}
variable "hostname" { type = string }
variable "zone_id" { type = string }
data "aws_availability_zones" "available" { state = "available" }
locals {
  name = "ledger-${var.environment}"
  prod = var.environment == "production"
  azs  = slice(data.aws_availability_zones.available.names, 0, 2)
}
