# Basic configuration for validation
project_name = "ecs-microservices"
environment  = "dev"
aws_region   = "us-east-1"

# VPC Configuration
vpc_cidr                = "10.0.0.0/16"
public_subnet_cidrs     = ["10.0.1.0/24", "10.0.2.0/24"]
private_subnet_cidrs    = ["10.0.3.0/24", "10.0.4.0/24"]

# ECS Task Resources
frontend_cpu    = 256
frontend_memory = 512
backend_cpu     = 512
backend_memory  = 1024

# Container Images
frontend_image_uri = "nginx:latest"
backend_image_uri  = "httpd:latest"

# GitHub Repository Configuration
github_repo_owner = "Devavrt1234"
github_repo_name  = "terraform-ecs-infra-code"
github_branch     = "main"

# MongoDB Atlas Configuration
mongodb_cluster_instance_size = "M10"

# Security Features
enable_guard_duty = true
enable_inspector  = true
enable_cloudtrail = true