terraform {
  required_version = ">= 1.9.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.70"
    }
  }

  # Remote state is intentionally not enabled for this portfolio environment.
  # For team use, uncomment and create the bucket/table with a bootstrap stack.
  # backend "s3" {
  #   bucket         = "CHANGE_ME-terraform-state"
  #   key            = "nexus-ai/dev/terraform.tfstate"
  #   region         = "ap-southeast-2"
  #   dynamodb_table = "terraform-locks"
  #   encrypt        = true
  # }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.tags
  }
}
