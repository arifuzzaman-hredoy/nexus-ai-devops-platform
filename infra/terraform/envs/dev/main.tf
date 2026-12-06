module "network" {
  source = "../../modules/network"

  name       = local.name
  cidr_block = var.vpc_cidr
  az_count   = var.az_count
  tags       = local.tags
}

module "ecr" {
  source = "../../modules/ecr"

  name = local.name
  tags = local.tags
}

module "artifacts" {
  source = "../../modules/s3"

  name                    = local.name
  environment             = var.environment
  artifact_retention_days = var.artifact_retention_days
  tags                    = local.tags
}

module "observability" {
  source = "../../modules/observability"

  name        = local.name
  environment = var.environment
  alert_email = var.alert_email
  tags        = local.tags
}

module "iam" {
  source = "../../modules/iam"

  name          = local.name
  bucket_arn    = module.artifacts.bucket_arn
  ecr_repo_arn  = module.ecr.repository_arn
  log_group_arn = module.observability.log_group_arn
  kms_key_arn   = module.artifacts.kms_key_arn
  tags          = local.tags
}

module "compute" {
  source = "../../modules/compute"

  count = var.enable_ec2 ? 1 : 0

  name             = local.name
  vpc_id           = module.network.vpc_id
  subnet_id        = module.network.public_subnet_ids[0]
  instance_type    = var.instance_type
  assign_public_ip = var.assign_public_ip
  instance_profile = module.iam.instance_profile_name
  tags             = local.tags
}

# CloudWatch CPU alarm for the optional demo instance. API SLO alerting lives in
# Prometheus/Alertmanager (see observability/).
resource "aws_cloudwatch_metric_alarm" "instance_cpu" {
  count = var.enable_ec2 ? 1 : 0

  alarm_name          = "${local.name}-cpu-high"
  alarm_description   = "Demo EC2 instance CPU above 80% for 10 minutes"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "CPUUtilization"
  namespace           = "AWS/EC2"
  period              = 300
  statistic           = "Average"
  threshold           = 80
  treat_missing_data  = "notBreaching"

  dimensions = {
    InstanceId = module.compute[0].instance_id
  }

  alarm_actions = [module.observability.alerts_topic_arn]
  ok_actions    = [module.observability.alerts_topic_arn]

  tags = local.tags
}
