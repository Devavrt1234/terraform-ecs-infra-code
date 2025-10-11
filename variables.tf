# Input Variables for AWS ECS Microservices Infrastructure

variable "project_name" {
  description = "Name of the project"
  type        = string
  default     = "ecs-microservices"
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "dev"
}

variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

# VPC Configuration
variable "vpc_cidr" {
  description = "CIDR block for VPC"
  type        = string
  default     = "10.0.0.0/16"
}

variable "public_subnet_cidrs" {
  description = "CIDR blocks for public subnets"
  type        = list(string)
  default     = ["10.0.1.0/24", "10.0.2.0/24"]
}

variable "private_subnet_cidrs" {
  description = "CIDR blocks for private subnets"
  type        = list(string)
  default     = ["10.0.3.0/24", "10.0.4.0/24"]
}

# ECS Task Configuration
variable "frontend_cpu" {
  description = "CPU units for frontend tasks"
  type        = number
  default     = 256
}

variable "frontend_memory" {
  description = "Memory (MiB) for frontend tasks"
  type        = number
  default     = 512
}

variable "backend_cpu" {
  description = "CPU units for backend tasks"
  type        = number
  default     = 512
}

variable "backend_memory" {
  description = "Memory (MiB) for backend tasks"
  type        = number
  default     = 1024
}

# MongoDB Atlas Configuration
variable "mongodb_atlas_project_id" {
  description = "MongoDB Atlas project ID"
  type        = string
  default     = ""
}

variable "mongodb_cluster_instance_size" {
  description = "MongoDB Atlas cluster instance size"
  type        = string
  default     = "M10"
}

# GitHub Repository Configuration
variable "github_repo_owner" {
  description = "GitHub repository owner"
  type        = string
  default     = ""
}

variable "github_repo_name" {
  description = "GitHub repository name"
  type        = string
  default     = ""
}

variable "github_branch" {
  description = "GitHub branch for CI/CD"
  type        = string
  default     = "main"
}

# Security Configuration
variable "enable_guard_duty" {
  description = "Enable AWS GuardDuty"
  type        = bool
  default     = true
}

variable "enable_inspector" {
  description = "Enable AWS Inspector"
  type        = bool
  default     = true
}

variable "enable_cloudtrail" {
  description = "Enable AWS CloudTrail"
  type        = bool
  default     = true
}

# Container Image Configuration
variable "frontend_image_uri" {
  description = "ECR URI for frontend container image"
  type        = string
  default     = "nginx:latest"  # Default to nginx for demo
}

variable "backend_image_uri" {
  description = "ECR URI for backend container image"
  type        = string
  default     = "httpd:latest"  # Default to httpd for demo
}

# Load Balancer Configuration
variable "certificate_arn" {
  description = "SSL certificate ARN for ALB"
  type        = string
  default     = ""
}

variable "domain_name" {
  description = "Domain name for the application"
  type        = string
  default     = ""
}

variable "github_oauth_token" {
  description = "GitHub OAuth token for CodePipeline"
  type        = string
  sensitive   = true
  default     = ""
}

variable "alert_email" {
  description = "Email address for CloudWatch alarms"
  type        = string
  default     = ""
}
