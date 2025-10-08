# Terragrunt Configuration
terraform {
  source = "../terraform"
}

# Generate an AWS provider block
generate "provider" {
  path      = "provider.tf"
  if_exists = "overwrite_terragrunt"
  contents  = <<EOF
provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Environment = var.environment
      Project     = var.project_name
      ManagedBy   = "terragrunt"
    }
  }
}
EOF
}

# Generate terraform backend configuration
remote_state {
  backend = "s3"
  generate = {
    path      = "backend.tf"
    if_exists = "overwrite"
  }
  config = {
    bucket = "terraform-state-${get_env("PROJECT_NAME", "default")}-${get_env("ENVIRONMENT", "dev")}-${random_id.bucket_suffix.hex}"
    key    = "terraform.tfstate"
    region = get_env("AWS_REGION", "us-east-1")
    
    dynamodb_table = "terraform-locks-${get_env("PROJECT_NAME", "default")}-${get_env("ENVIRONMENT", "dev")}"
    encrypt        = true
  }
}

# Generate a random bucket suffix
generate "random_id" {
  path      = "random.tf"
  if_exists = "overwrite_terragrunt"
  contents  = <<EOF
resource "random_id" "bucket_suffix" {
  byte_length = 4
}
EOF
}