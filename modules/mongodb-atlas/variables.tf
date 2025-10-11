variable "project_name" {
  description = "Name of the project"
  type        = string
}

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "vpc_id" {
  description = "ID of the VPC"
  type        = string
}

variable "vpc_cidr_block" {
  description = "CIDR block of the VPC"
  type        = string
}

variable "aws_account_id" {
  description = "AWS Account ID"
  type        = string
}

variable "aws_region" {
  description = "AWS region"
  type        = string
}

variable "route_table_ids" {
  description = "List of route table IDs for VPC peering"
  type        = list(string)
}

variable "mongodb_atlas_project_id" {
  description = "MongoDB Atlas project ID (optional, creates new if empty)"
  type        = string
  default     = ""
}

variable "cluster_instance_size" {
  description = "MongoDB Atlas cluster instance size"
  type        = string
  default     = "M10"
  
  validation {
    condition = contains([
      "M0", "M2", "M5", "M10", "M20", "M30", "M40", "M50", "M60", "M80", 
      "M100", "M140", "M200", "M300", "M400", "M600", "M700"
    ], var.cluster_instance_size)
    error_message = "Invalid cluster instance size. Must be a valid MongoDB Atlas instance size."
  }
}

variable "allowed_ip_addresses" {
  description = "List of IP addresses allowed to access MongoDB Atlas"
  type        = list(string)
  default     = []
}