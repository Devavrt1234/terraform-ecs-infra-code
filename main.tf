# AWS ECS Microservices Infrastructure
# Based on the reference architecture with Security Management Tools, ECS Services, and MongoDB Atlas integration

terraform {
  required_version = ">= 1.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    mongodbatlas = {
      source  = "mongodb/mongodbatlas"
      version = "~> 1.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
  
  default_tags {
    tags = {
      Project     = var.project_name
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}

provider "mongodbatlas" {
  # Configure with your MongoDB Atlas credentials
  # public_key  = var.mongodbatlas_public_key
  # private_key = var.mongodbatlas_private_key
}

# Data sources
data "aws_availability_zones" "available" {
  state = "available"
}

data "aws_caller_identity" "current" {}

# VPC Module
module "vpc" {
  source = "./modules/vpc"
  
  project_name         = var.project_name
  environment         = var.environment
  vpc_cidr           = var.vpc_cidr
  availability_zones = slice(data.aws_availability_zones.available.names, 0, 2)
  
  public_subnet_cidrs  = var.public_subnet_cidrs
  private_subnet_cidrs = var.private_subnet_cidrs
}

# Security Management Tools
module "security" {
  source = "./modules/security"
  
  project_name = var.project_name
  environment  = var.environment
  vpc_id      = module.vpc.vpc_id
  
  depends_on = [module.vpc]
}

# Application Load Balancer
module "alb" {
  source = "./modules/alb"
  
  project_name       = var.project_name
  environment       = var.environment
  vpc_id           = module.vpc.vpc_id
  public_subnet_ids = module.vpc.public_subnet_ids
  security_group_id = module.security.alb_security_group_id
  
  depends_on = [module.vpc, module.security]
}

# ECS Cluster and Services
module "ecs" {
  source = "./modules/ecs"
  
  project_name        = var.project_name
  environment        = var.environment
  vpc_id             = module.vpc.vpc_id
  private_subnet_ids = module.vpc.private_subnet_ids
  alb_target_group_arn = module.alb.target_group_arn
  
  # Security Groups
  frontend_security_group_id = module.security.frontend_security_group_id
  backend_security_group_id  = module.security.backend_security_group_id
  
  # IAM Roles
  execution_role_arn = module.security.ecs_task_execution_role_arn
  task_role_arn     = module.security.ecs_task_role_arn
  
  # Task configurations
  frontend_cpu       = var.frontend_cpu
  frontend_memory    = var.frontend_memory
  backend_cpu        = var.backend_cpu
  backend_memory     = var.backend_memory
  frontend_image_uri = var.frontend_image_uri
  backend_image_uri  = var.backend_image_uri
  
  depends_on = [module.vpc, module.security, module.alb]
}

# MongoDB Atlas Integration
module "mongodb_atlas" {
  source = "./modules/mongodb-atlas"
  
  project_name = var.project_name
  environment  = var.environment
  
  # VPC Peering
  vpc_id               = module.vpc.vpc_id
  vpc_cidr_block      = module.vpc.vpc_cidr_block
  aws_account_id      = data.aws_caller_identity.current.account_id
  aws_region          = var.aws_region
  route_table_ids     = module.vpc.private_route_table_ids
  
  # MongoDB Atlas configuration
  mongodb_atlas_project_id = var.mongodb_atlas_project_id
  cluster_instance_size    = var.mongodb_cluster_instance_size
  
  depends_on = [module.vpc]
}

# CodePipeline for CI/CD
module "codepipeline" {
  source = "./modules/codepipeline"
  
  project_name    = var.project_name
  environment     = var.environment
  
  # Source configuration
  github_repo_owner  = var.github_repo_owner
  github_repo_name   = var.github_repo_name
  github_branch      = var.github_branch
  github_oauth_token = var.github_oauth_token
  
  # ECS deployment targets
  ecs_cluster_name      = module.ecs.cluster_name
  frontend_service_name = module.ecs.frontend_service_name
  backend_service_name  = module.ecs.backend_service_name
  
  depends_on = [module.ecs]
}

# CloudWatch and Monitoring
module "monitoring" {
  source = "./modules/monitoring"
  
  project_name     = var.project_name
  environment      = var.environment
  ecs_cluster_name = module.ecs.cluster_name
  alb_arn_suffix   = module.alb.alb_arn_suffix
  alert_email      = var.alert_email
  
  depends_on = [module.ecs, module.alb]
}
