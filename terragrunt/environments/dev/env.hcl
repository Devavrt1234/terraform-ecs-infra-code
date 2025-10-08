# Environment-specific configuration
locals {
  environment = "dev"
  aws_region  = "us-east-1"
  
  # Environment-specific tags
  common_tags = {
    Environment   = local.environment
    ManagedBy    = "terragrunt"
    Owner        = "devops-team"
    CostCenter   = "engineering"
  }
}