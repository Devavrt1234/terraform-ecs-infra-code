output "cluster_id" {
  description = "MongoDB Atlas cluster ID"
  value       = mongodbatlas_cluster.main.cluster_id
}

output "cluster_name" {
  description = "MongoDB Atlas cluster name"
  value       = mongodbatlas_cluster.main.name
}

output "connection_string" {
  description = "MongoDB Atlas connection string"
  value       = mongodbatlas_cluster.main.connection_strings[0].standard_srv
  sensitive   = true
}

output "connection_string_private" {
  description = "MongoDB Atlas private connection string"
  value       = mongodbatlas_cluster.main.connection_strings[0].private_srv
  sensitive   = true
}

output "database_username" {
  description = "Database username"
  value       = mongodbatlas_database_user.main.username
}

output "secrets_manager_arn" {
  description = "ARN of the Secrets Manager secret containing MongoDB credentials"
  value       = aws_secretsmanager_secret.mongodb_credentials.arn
}

output "vpc_peering_connection_id" {
  description = "VPC Peering connection ID"
  value       = mongodbatlas_network_peering.main.connection_id
}

output "atlas_cidr_block" {
  description = "MongoDB Atlas CIDR block"
  value       = mongodbatlas_network_peering.main.atlas_cidr_block
}

output "project_id" {
  description = "MongoDB Atlas project ID"
  value       = local.project_id
}