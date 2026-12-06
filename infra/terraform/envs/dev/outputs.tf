output "vpc_id" {
  description = "Platform VPC ID"
  value       = module.network.vpc_id
}

output "public_subnet_ids" {
  description = "Public subnet IDs (no NAT gateway is created)"
  value       = module.network.public_subnet_ids
}

output "ecr_repository_url" {
  description = "Push the API image here"
  value       = module.ecr.repository_url
}

output "artifact_bucket" {
  description = "S3 bucket for ML artifacts and model exports"
  value       = module.artifacts.bucket_name
}

output "log_group_name" {
  description = "CloudWatch log group for the platform"
  value       = module.observability.log_group_name
}

output "alerts_topic_arn" {
  description = "SNS topic for CloudWatch alarms"
  value       = module.observability.alerts_topic_arn
}

output "instance_id" {
  description = "Demo instance ID when enable_ec2 is true"
  value       = var.enable_ec2 ? module.compute[0].instance_id : null
}
