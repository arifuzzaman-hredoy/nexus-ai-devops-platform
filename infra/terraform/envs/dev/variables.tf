variable "aws_region" {
  description = "AWS region for all resources"
  type        = string
  default     = "ap-southeast-2"
}

variable "project" {
  description = "Project name used in resource names"
  type        = string
  default     = "nexus-ai"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging or prod"
  }
}

variable "vpc_cidr" {
  description = "CIDR block for the platform VPC (no NAT gateway is created)"
  type        = string
  default     = "10.42.0.0/16"
}

variable "az_count" {
  description = "Number of public subnets / availability zones"
  type        = number
  default     = 2

  validation {
    condition     = var.az_count >= 1 && var.az_count <= 3
    error_message = "az_count must be between 1 and 3"
  }
}

variable "enable_ec2" {
  description = "Create a single demo EC2 instance (t3.micro). Disabled by default to avoid charges."
  type        = bool
  default     = false
}

variable "instance_type" {
  description = "Instance type used when enable_ec2 is true"
  type        = string
  default     = "t3.micro"
}

variable "assign_public_ip" {
  description = "Assign a public IPv4 to the demo instance (small hourly charge)"
  type        = bool
  default     = false
}

variable "alert_email" {
  description = "Optional email for CloudWatch alarm notifications (empty disables SNS)"
  type        = string
  default     = ""
}

variable "artifact_retention_days" {
  description = "Days before non-current S3 artifact versions expire"
  type        = number
  default     = 30
}
