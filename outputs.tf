# Outputs for AWS ECS Microservices Infrastructure

# VPC Outputs
output "vpc_id" {
  description = "ID of the VPC"
  value       = module.vpc.vpc_id
}

output "public_subnet_ids" {
  description = "IDs of the public subnets"
  value       = module.vpc.public_subnet_ids
}

output "private_subnet_ids" {
  description = "IDs of the private subnets"
  value       = module.vpc.private_subnet_ids
}

# Security Outputs
output "kms_key_id" {
  description = "The ID of the KMS encryption key"
  value       = module.security.kms_key_id
}

output "guardduty_detector_id" {
  description = "The ID of the GuardDuty detector"
  value       = module.security.guardduty_detector_id
}

# Load Balancer Outputs
output "alb_dns_name" {
  description = "The DNS name of the Application Load Balancer"
  value       = module.alb.alb_dns_name
}

output "alb_zone_id" {
  description = "The zone ID of the Application Load Balancer"
  value       = module.alb.alb_zone_id
}

# ECS Outputs
output "ecs_cluster_name" {
  description = "Name of the ECS cluster"
  value       = module.ecs.cluster_name
}

output "ecs_cluster_id" {
  description = "ID of the ECS cluster"
  value       = module.ecs.cluster_id
}

output "frontend_service_name" {
  description = "Name of the frontend ECS service"
  value       = module.ecs.frontend_service_name
}

output "backend_service_name" {
  description = "Name of the backend ECS service"
  value       = module.ecs.backend_service_name
}

# MongoDB Atlas Outputs
output "mongodb_atlas_connection_string" {
  description = "MongoDB Atlas connection string"
  value       = module.mongodb_atlas.connection_string
  sensitive   = true
}

# CodePipeline Outputs
output "codepipeline_name" {
  description = "Name of the CodePipeline"
  value       = module.codepipeline.pipeline_name
}

# Application URL
output "application_url" {
  description = "URL to access the application"
  value       = "http://${module.alb.alb_dns_name}"
}

# Security Information
output "security_summary" {
  description = "Summary of security features enabled"
  value = {
    guard_duty_enabled  = var.enable_guard_duty
    inspector_enabled   = var.enable_inspector
    cloudtrail_enabled  = var.enable_cloudtrail
    kms_encryption     = "Enabled with automatic key rotation"
    vpc_flow_logs      = "Enabled"
  }
}