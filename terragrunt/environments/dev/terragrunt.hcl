# Include the root terragrunt.hcl configuration
include "root" {
  path = find_in_parent_folders()
}

# Include environment-specific configuration
include "env" {
  path   = "${dirname(find_in_parent_folders())}/env.hcl"
  expose = true
}

# Environment-specific inputs
inputs = {
  # Project Configuration
  project_name = "my-webapp"
  app_name     = "node-api"
  environment  = "dev"
  aws_region   = "us-east-1"

  # Application Configuration
  app_port = 3000

  # ECS Configuration - Development settings
  ecs_task_cpu                      = 256
  ecs_task_memory                   = 512
  ecs_service_desired_count         = 1        # Lower for dev
  health_check_grace_period_seconds = 300

  # Auto Scaling Configuration
  enable_autoscaling       = false             # Disabled for dev
  autoscaling_min_capacity = 1
  autoscaling_max_capacity = 3                 # Lower for dev

  # Cost Optimization for Development
  enable_fargate_spot     = false
  single_nat_gateway      = true               # Cost saving
  enable_vpc_endpoints    = false              # Cost saving

  # Database Configuration - Smaller for dev
  db_instance_class        = "db.t3.micro"     # Smallest instance
  db_allocated_storage     = 20
  db_max_allocated_storage = 50                # Lower limit for dev
  deletion_protection      = false             # Allow deletion in dev
  skip_final_snapshot      = true              # Skip snapshot in dev

  # Monitoring & Logging - Reduced retention for dev
  performance_insights_enabled = false         # Cost saving
  monitoring_interval          = 0             # Disabled for cost
  log_retention_in_days        = 3             # Shorter retention

  # Load Balancer Configuration
  enable_alb_deletion_protection = false       # Allow deletion in dev
  enable_alb_access_logs         = false       # Disabled for cost
  enable_sticky_sessions         = false

  # WAF Configuration
  waf_rate_limit = 1000                        # Lower limit for dev
}