# MongoDB Atlas Module - Database with VPC Peering

# MongoDB Atlas Project
resource "mongodbatlas_project" "main" {
  count = var.mongodb_atlas_project_id == "" ? 1 : 0
  name  = "${var.project_name}-${var.environment}"
}

# Use existing project or newly created one
locals {
  project_id = var.mongodb_atlas_project_id != "" ? var.mongodb_atlas_project_id : mongodbatlas_project.main[0].id
}

# MongoDB Atlas Cluster
resource "mongodbatlas_cluster" "main" {
  project_id   = local.project_id
  name         = "${var.project_name}-${var.environment}-cluster"
  
  # Provider Settings
  provider_name               = "AWS"
  provider_region_name        = upper(replace(var.aws_region, "-", "_"))
  provider_instance_size_name = var.cluster_instance_size
  
  # Cluster Configuration
  cluster_type   = "REPLICASET"
  mongo_db_major_version = "7.0"
  
  # Auto-scaling configuration
  provider_auto_scaling_compute_enabled = true
  provider_auto_scaling_compute_scale_down_enabled = true
  
  # Backup configuration
  backup_enabled                 = true
  auto_scaling_disk_gb_enabled   = true
  
  # Advanced configuration
  advanced_configuration {
    javascript_enabled                   = false
    minimum_enabled_tls_protocol        = "TLS1_2"
    no_table_scan                       = false
    oplog_size_mb                       = 2048
    sample_size_bi_connector            = 5000
    sample_refresh_interval_bi_connector = 300
  }

  tags {
    key   = "Environment"
    value = var.environment
  }

  tags {
    key   = "Project"
    value = var.project_name
  }
}

# Database User
resource "mongodbatlas_database_user" "main" {
  username           = "${var.project_name}_user"
  password           = random_password.db_password.result
  project_id         = local.project_id
  auth_database_name = "admin"

  roles {
    role_name     = "readWriteAnyDatabase"
    database_name = "admin"
  }

  labels {
    key   = "Environment"
    value = var.environment
  }
}

# Random password for database user
resource "random_password" "db_password" {
  length  = 16
  special = true
}

# Store password in AWS Secrets Manager
resource "aws_secretsmanager_secret" "mongodb_credentials" {
  name = "${var.project_name}-${var.environment}-mongodb-credentials"
  
  tags = {
    Name = "${var.project_name}-${var.environment}-mongodb-credentials"
  }
}

resource "aws_secretsmanager_secret_version" "mongodb_credentials" {
  secret_id = aws_secretsmanager_secret.mongodb_credentials.id
  secret_string = jsonencode({
    username = mongodbatlas_database_user.main.username
    password = mongodbatlas_database_user.main.password
    connection_string = replace(
      mongodbatlas_cluster.main.connection_strings[0].standard_srv,
      "mongodb+srv://",
      "mongodb+srv://${mongodbatlas_database_user.main.username}:${mongodbatlas_database_user.main.password}@"
    )
  })
}

# Network Access (VPC Peering)
resource "mongodbatlas_network_peering" "main" {
  accepter_region_name   = var.aws_region
  project_id             = local.project_id
  container_id           = mongodbatlas_cluster.main.container_id
  provider_name          = "AWS"
  route_table_cidr_block = var.vpc_cidr_block
  vpc_id                 = var.vpc_id
  aws_account_id         = var.aws_account_id
}

# AWS VPC Peering Connection Accepter
resource "aws_vpc_peering_connection_accepter" "main" {
  vpc_peering_connection_id = mongodbatlas_network_peering.main.connection_id
  auto_accept               = true

  tags = {
    Name = "${var.project_name}-${var.environment}-mongodb-peering"
  }
}

# Route table entries for MongoDB Atlas
resource "aws_route" "mongodb_atlas" {
  count                     = length(var.route_table_ids)
  route_table_id            = var.route_table_ids[count.index]
  destination_cidr_block    = mongodbatlas_network_peering.main.atlas_cidr_block
  vpc_peering_connection_id = mongodbatlas_network_peering.main.connection_id

  depends_on = [aws_vpc_peering_connection_accepter.main]
}

# Project IP Access List (Allow VPC CIDR)
resource "mongodbatlas_project_ip_access_list" "vpc" {
  project_id = local.project_id
  cidr_block = var.vpc_cidr_block
  comment    = "VPC CIDR access for ${var.project_name}-${var.environment}"
}

# Project IP Access List (Allow specific IPs if needed)
resource "mongodbatlas_project_ip_access_list" "office" {
  count      = length(var.allowed_ip_addresses)
  project_id = local.project_id
  ip_address = var.allowed_ip_addresses[count.index]
  comment    = "Office IP access"
}